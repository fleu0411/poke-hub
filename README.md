# PokeHub

**One app for all your Pokemon games.** Switch + DS game library, the BDSP and NDS randomizers, a Ryujinx mod manager with one-click profiles, automatic save backups with save slots, and the full BDSP Co-op v0.4.1 hub, in one Windows `PokeHub.exe`.

**[Download PokeHub.exe](https://github.com/fleu0411/poke-hub/releases/latest/download/PokeHub.exe)** · [Website](https://fleu0411.github.io/poke-hub/)

> No games, ROMs, Switch firmware or keys are included or downloaded, ever. You use your own.

## Quick start
1. Double-click **PokeHub.exe**. If SmartScreen warns you, click *More info*, then *Run anyway* (the exe is unsigned).
2. **Library** tab: click **Auto-Find My Games**, or **Add Games Folder...**.
3. Pick a game and press **PLAY**. Ryujinx opens `.nsp`/`.xci` files and melonDS or DeSmuME opens `.nds` files. Your save is backed up before and after every session.

No emulator yet? Go to **Settings** and click **Download & Install** next to melonDS. For Ryujinx, the button opens the official download page if no automatic download is available.

## Tabs
| Tab | What it does |
|---|---|
| **Library** | Scans for `.nsp` / `.xci` (SWITCH) and `.nds` (DS). Has clean titles, search, a system filter, favorites, playtime and last played (stored in `~/PokeHub/library.json`). Each game has buttons for Play, Randomize, Mods, Saves and Open Folder. |
| **Randomizer** | Switch: runs the BDSP randomizer engine on your Brilliant Diamond RomFS/ExeFS dump and installs the result straight into Ryujinx as `BDSP_Randomizer`. DS: runs the NDS randomizer engine and saves `<game> [Random <seed>].nds` next to your original, which is left untouched, then adds the new file to the Library. Simple checkboxes, difficulty, seed, **Copy Seed for Brother** and **Paste Brother's Seed**. |
| **Mods & Profiles** | Turns Ryujinx mods on and off: off mods are moved to `mods/pokehub_disabled`, and `games/<id>/mods.json` is kept in sync. Profiles: Vanilla, Co-op, Randomized, Randomized + Co-op, plus your own. **Export Setup for Brother (.zip)** and **Import Setup from Brother** share settings only. |
| **Co-op** | The BDSP Co-op v0.4.1 hub. Host or join, **Start Host Server**, **Install Co-op to Ryujinx** (installs the v0.4.1 `subsdk9` and `libbdsp_coop.nro`) and **Open Live Co-op Dashboard** (live party and feed, Sinnoh Map, Shared PC Box, Soul-Link, Gift, Trade, Warp). Warns you when two players share a name. |
| **Saves** | Finds Ryujinx saves through Ryujinx's save index, and DS `.sav` / `.dsv` files. Timestamped backups go in `~/PokeHub/save_backups/`. **Restore** and **Switch Slot** always back up the current save first. Named save slots let you keep separate runs. |
| **Settings** | Auto-detects Ryujinx, its data folder (including portable installs), melonDS and DeSmuME. Shows whether your own prod.keys and firmware are present. One-click graphics presets for Vulkan, shader cache, VSync and 1x/2x/3x resolution, with `Config.json` backed up first, plus a PS4 controller tip. |

Run `PokeHub.exe --relay 27015` to start a headless co-op host.

## Development
```
pip install -r requirements-dev.txt
xvfb-run -a pytest -q        # or plain pytest on Windows
python PokeHub.py
build_windows.bat            # -> dist\PokeHub.exe
```
Bundled engines: `bdsprand/` from [bdsp-randomizer](https://github.com/fleu0411/bdsp-randomizer), `ndsrand/` from the NDS randomizer, and `pokehub/coop/` from [bdsp-coop](https://github.com/fleu0411/bdsp-coop) v0.4.1 (the open-source Skyline `subsdk9` loader and the co-op plugin). New platforms such as 3DS are planned. Each platform is a file extension plus an emulator entry in `library.py`, `launcher.py` and `paths.py`.
