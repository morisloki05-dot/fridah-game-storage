#!/usr/bin/env python3
"""
add-game.py — publish a game build to a GitHub repository and register it in
the Fridah Game Storage catalog (games.json).

What it does
------------
1. Creates (or reuses) a release tagged with --tag in the target repository.
2. Uploads one or more build files as release assets.
3. Adds or updates the game's entry in games.json.
4. Regenerates the catalog table in README.md.

Usage
-----
    export GH_TOKEN=ghp_xxxxxxxx
    python3 tools/add-game.py \
        --repo morisloki05-dot/MyGame \
        --slug my-game \
        --title "My Game" \
        --description "One line pitch." \
        --tag v1.0.0 \
        --file dist/MyGame.html \
        --play https://morisloki05-dot.github.io/MyGame/ \
        --tags action,puzzle

Add --dry-run to see what would happen without touching GitHub.

The token needs the `repo` scope. Never commit a token to this repository.
"""
import argparse
import datetime
import json
import mimetypes
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
UPLOADS = "https://uploads.github.com"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG = os.path.join(ROOT, "games.json")
README = os.path.join(ROOT, "README.md")


# --------------------------------------------------------------------- github
def token():
    t = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not t:
        sys.exit("error: set GH_TOKEN to a GitHub token with the `repo` scope")
    return t


def request(method, url, data=None, headers=None, raw=False):
    hdrs = {
        "Authorization": f"Bearer {token()}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "fridah-game-storage",
    }
    if headers:
        hdrs.update(headers)
    body = data
    if data is not None and not raw:
        body = json.dumps(data).encode()
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            payload = resp.read()
            return json.loads(payload) if payload else {}
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")
        if e.code == 404 and method == "GET":
            return None
        sys.exit(f"error: {method} {url} -> {e.code}\n{detail}")


def get_or_create_release(repo, tag, name, body, dry):
    existing = request("GET", f"{API}/repos/{repo}/releases/tags/{tag}")
    if existing:
        print(f"· release {tag} already exists in {repo}")
        return existing
    print(f"· creating release {tag} in {repo}")
    if dry:
        return {"upload_url": f"{UPLOADS}/repos/{repo}/releases/0/assets{{?name,label}}"}
    return request(
        "POST",
        f"{API}/repos/{repo}/releases",
        {"tag_name": tag, "name": name, "body": body, "draft": False, "prerelease": False},
    )


def upload_asset(release, path, dry):
    name = os.path.basename(path)
    size = os.path.getsize(path)
    print(f"· uploading {name} ({size / 1024:.0f} KB)")
    if dry:
        return {"name": name, "size": size, "browser_download_url": f"(dry-run)/{name}"}
    url = release["upload_url"].split("{")[0] + "?name=" + urllib.parse.quote(name)
    ctype = mimetypes.guess_type(name)[0] or "application/octet-stream"
    with open(path, "rb") as fh:
        data = fh.read()
    return request("POST", url, data=data, headers={"Content-Type": ctype}, raw=True)


# -------------------------------------------------------------------- catalog
def load_catalog():
    with open(CATALOG, encoding="utf8") as fh:
        return json.load(fh)


def save_catalog(cat):
    cat["updated"] = datetime.date.today().isoformat()
    cat["games"].sort(key=lambda g: g["title"].lower())
    with open(CATALOG, "w", encoding="utf8") as fh:
        json.dump(cat, fh, indent=2, ensure_ascii=False)
        fh.write("\n")


def upsert(cat, entry):
    for i, g in enumerate(cat["games"]):
        if g["slug"] == entry["slug"]:
            merged = {**g, **entry}
            merged["downloads"] = {**g.get("downloads", {}), **entry.get("downloads", {})}
            cat["games"][i] = merged
            return "updated"
    cat["games"].append(entry)
    return "added"


def asset_key(name):
    lower = name.lower()
    if lower.endswith(".html"):
        return "standalone_html"
    if lower.endswith(".zip"):
        return "source_zip"
    if lower.endswith(".apk"):
        return "android_apk"
    if lower.endswith(".exe"):
        return "windows_exe"
    if lower.endswith(".dmg"):
        return "macos_dmg"
    return re.sub(r"\W+", "_", os.path.splitext(name)[0]).strip("_")


def render_readme(cat):
    with open(README, encoding="utf8") as fh:
        text = fh.read()
    rows = ["| Game | Version | Size | Play | Download |", "| --- | --- | --- | --- | --- |"]
    for g in cat["games"]:
        dl = g.get("downloads", {})
        primary = dl.get("standalone_html") or dl.get("source_zip") or next(iter(dl.values()), "#")
        label = "HTML build" if dl.get("standalone_html") else "Build"
        play = f"[Play]({g['play']})" if g.get("play") else "—"
        rows.append(
            f"| **{g['title']}**<br><sub>{g['description']}</sub> "
            f"| {g.get('version', '—')} | {g.get('size_mb', '—')} MB | {play} "
            f"| [{label}]({primary}) · [source](https://github.com/{g['repo']}) |"
        )
    table = "\n".join(rows)
    pattern = re.compile(r"(<!-- CATALOG:START -->)(.*?)(<!-- CATALOG:END -->)", re.S)
    text = pattern.sub(lambda m: f"{m.group(1)}\n{table}\n{m.group(3)}", text)
    with open(README, "w", encoding="utf8") as fh:
        fh.write(text)
    print("· README catalog table regenerated")


# ----------------------------------------------------------------------- main
def main():
    p = argparse.ArgumentParser(description="Publish a game build and register it in the catalog.")
    p.add_argument("--repo", required=True, help="owner/repo that hosts the game")
    p.add_argument("--slug", required=True, help="url-safe identifier, e.g. my-game")
    p.add_argument("--title", required=True)
    p.add_argument("--description", required=True)
    p.add_argument("--version", default="1.0.0")
    p.add_argument("--tag", default=None, help="release tag (default: v<version>)")
    p.add_argument("--file", action="append", required=True, help="build file to upload (repeatable)")
    p.add_argument("--play", default="", help="live play URL (GitHub Pages etc.)")
    p.add_argument("--tags", default="", help="comma-separated genre tags")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    tag = args.tag or f"v{args.version}"
    for f in args.file:
        if not os.path.isfile(f):
            sys.exit(f"error: no such file: {f}")

    release = get_or_create_release(
        args.repo, tag, f"{args.title} {tag}",
        f"Release {tag} of {args.title}.", args.dry_run,
    )

    downloads = {}
    total_mb = 0.0
    for f in args.file:
        asset = upload_asset(release, f, args.dry_run)
        downloads[asset_key(asset["name"])] = asset["browser_download_url"]
        total_mb = max(total_mb, asset["size"] / (1024 * 1024))

    entry = {
        "slug": args.slug,
        "title": args.title,
        "version": args.version,
        "status": "released",
        "description": args.description,
        "repo": args.repo,
        "play": args.play,
        "release": f"https://github.com/{args.repo}/releases/tag/{tag}",
        "downloads": downloads,
        "platforms": ["web", "windows", "macos", "linux"],
        "tags": [t.strip() for t in args.tags.split(",") if t.strip()],
        "size_mb": round(total_mb, 1),
        "added": datetime.date.today().isoformat(),
    }

    cat = load_catalog()
    action = upsert(cat, entry)
    save_catalog(cat)
    render_readme(cat)
    print(f"✓ {action} {args.title} in games.json")
    print("  next: git add games.json README.md && git commit && git push")


if __name__ == "__main__":
    main()
