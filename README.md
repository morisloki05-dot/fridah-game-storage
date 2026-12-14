# Fridah Game Storage

A simple, GitHub-native way to store, version and distribute games. Every game lives in its own repository, and every build is attached to a tagged GitHub Release — so downloads are permanent, versioned and need no server of our own.

This repository is the **catalog**: one `games.json` file describing what exists, plus a small tool that publishes a new build and registers it here automatically.

## Games

<!-- CATALOG:START -->
| Game | Version | Size | Play | Download |
|---|---:|---:|---|---|
| **FTA: Fridah Theft Auto**<br><sub>Original browser open-world driving sandbox with 14 vehicle classes.</sub> | 1.2.0 | 0.6 MB | [Play](https://morisloki05-dot.github.io/FTA-Fridah-Theft-Auto/) | [HTML build](https://github.com/morisloki05-dot/FTA-Fridah-Theft-Auto/releases/download/v1.2.0/FTA-Fridah-Theft-Auto-v1.2.0.html) · [source](https://github.com/morisloki05-dot/FTA-Fridah-Theft-Auto) |
| **FTA: Fridah Theft Auto — PSP**<br><sub>Original PPSSPP homebrew build with ISO and EBOOT.</sub> | 1.0.0 | 1.8 MB | — | [ISO](https://github.com/morisloki05-dot/FTA-Fridah-Theft-Auto-PSP/releases/download/v1.0.0/FTA-Fridah-Theft-Auto-PSP.iso) · [EBOOT](https://github.com/morisloki05-dot/FTA-Fridah-Theft-Auto-PSP/releases/download/v1.0.0/EBOOT.PBP) · [source](https://github.com/morisloki05-dot/FTA-Fridah-Theft-Auto-PSP) |

## How it is organised

```
games.json            the catalog — the single source of truth
tools/add-game.py     publish a build + register it in the catalog
README.md             this page (table generated from games.json)
```

Each game keeps its own code and assets in its own repository. This repository never stores binaries: it stores *links* to release assets, so the catalog stays tiny and fast to clone.

```
<game repo>                       <this repo>
├── src/ ...                      ├── games.json      ──► title, version, repo, play URL
├── dist/MyGame.html              │                      download URLs
└── Releases                      └── README.md       ──► generated table
    └── v1.0.0
        ├── MyGame-v1.0.0.html   ◄── direct download
        └── MyGame-v1.0.0.zip    ◄── source + build
```

## Adding a game

**1. Create the game repository** and push the game to it.

**2. Build a downloadable artifact.** For browser games a single self-contained `.html` file is ideal — it can be double-clicked and played offline. Also ship a source `.zip`.

**3. Publish and register it:**

```bash
export GH_TOKEN=ghp_...            # a token with the `repo` scope

python3 tools/add-game.py \
  --repo morisloki05-dot/MyGame \
  --slug my-game \
  --title "My Game" \
  --description "One line pitch for the catalog." \
  --version 1.0.0 \
  --file dist/MyGame.html \
  --file dist/MyGame-source.zip \
  --play https://morisloki05-dot.github.io/MyGame/ \
  --tags action,puzzle
```

The tool creates the release, uploads every `--file`, adds the entry to `games.json`, and regenerates the table above. Then commit and push:

```bash
git add games.json README.md && git commit -m "Add My Game 1.0.0" && git push
```

**4. Optional — host it for free** by enabling GitHub Pages in the game repository (`Settings → Pages → Deploy from branch → main / root`). The `--play` link then opens the game straight in a browser.

## Updating a game

Run the same command with the new `--version` and files. Existing entries are matched by `--slug`, downloads are merged, and the previous release stays available at its own tag — nothing is ever overwritten.

## Catalog fields

| Field | Meaning |
| --- | --- |
| `slug` | stable identifier, used to update an entry |
| `title`, `description` | shown in the table |
| `version`, `status` | current release and `released` / `beta` / `planned` |
| `repo` | `owner/name` of the game repository |
| `play` | optional live URL (GitHub Pages, itch.io, …) |
| `release` | link to the tagged release |
| `downloads` | map of asset kind → direct URL (`standalone_html`, `source_zip`, `android_apk`, …) |
| `platforms`, `tags` | free-form arrays for filtering |
| `size_mb`, `added` | display metadata |

## Notes

- The token is read from `GH_TOKEN` and never written to disk by these tools. Do not commit it.
- Only publish games and assets you have the right to distribute.
- Release assets have a 2 GB per-file limit; the catalog itself is plain text and stays under a few KB.
