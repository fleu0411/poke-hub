# PokeHub

**One app for all your Pokemon games.** Switch, DS and Game Boy Advance games in one cover-art library, with the BDSP, NDS and Gen 3 randomizers built in, emulators that play right inside the app, co-op for every platform, save backups and Discord Rich Presence.

**[Download PokeHub.exe](https://github.com/fleu0411/poke-hub/releases/latest/download/PokeHub.exe)** · [Website](https://fleu0411.github.io/poke-hub/)

> PokeHub never includes or downloads games, ROMs, BIOS, Switch firmware or keys. Use your own legally dumped copies.

## Features

- **Library with covers**: games are split into Nintendo Switch, Nintendo DS and Game Boy Advance sections. Covers come from the DS ROM's own icon, libretro box art (downloaded in the background and cached) or a generated cover. Right-click > Set Custom Picture to use your own. There's search, filters (All / Switch / DS / GBA / Favorites) and a big Play button.
- **Now Playing, inside the app**: Ryujinx, melonDS/DeSmuME and mGBA/VBA-M are docked into PokeHub on Windows. The top bar has Settings & Controls, Backup Save, Fullscreen (Esc exits), Pop Out/Dock and Stop Emulation. Stop Emulation closes the emulator safely, backs up your save and logs your playtime.
- **Co-op sidebar**: a resizable, dockable co-op panel next to the game while you play.
- **Full randomizer settings**: every real option of each engine, grouped into Starters, Wild Encounters, Trainers & Bosses, Pokemon Attributes, Moves & Movesets, Items/Static/Gift and Quality of Life. There are presets, and one share code holds the seed plus every setting.
- **Native emulator settings**: change graphics, audio/system and controls for Ryujinx (Config.json, with GPU presets, automatic backup and Undo), melonDS (toml/ini) and mGBA (config.ini) right in PokeHub. Settings PokeHub doesn't know about are kept.
- **Co-op for every platform**:
  - **Switch BDSP Live Overworld**: see each other in the game, plus trades, gifts and Soul-Link.
  - **DS/GBA Co-op & Soul-Link**: a room server shows your partner's game, badges and saves live. It also syncs your Soul-Link pairs (when one of you marks a Pokemon as fainted, the other is told) and sends quick pings. There are also helpers for melonDS local multiplayer and the mGBA link cable.
- **One-click emulators**: official open-source melonDS and mGBA downloads. Existing Ryujinx, melonDS, DeSmuME, mGBA and VBA-M installs are found automatically.
- **Saves**: automatic backups before every session, plus restore and named slots (Switch, DS .sav/.dsv, GBA .sav/.srm).
- **Discord Rich Presence**: shows "Playing <game>" while you play. Turn it on and paste your Discord application ID in Settings > General.

- **Crash reports**: if PokeHub crashes, a crash log is saved to \`PokeHub/logs\` and sent automatically to the developer so it can be fixed. The report has the PokeHub version, OS, Python version, the page you were on and the error traceback. Your user name and home folder are removed first.

## Supported games (randomizers)

| Randomizer | Game | Status |
|---|---|---|
| Switch (BDSP) | Pokemon Brilliant Diamond v1.0.0 | Supported |
| Switch (BDSP) | Shining Pearl | Not supported yet |
| DS (Gen 4/5) | Pokemon Black 2 (US), Boundless | Tested |
| DS (Gen 4/5) | Pokemon White 2 | Supported, untested |
| DS (Gen 4/5) | Black/White, HeartGold/SoulSilver, Platinum, Diamond/Pearl | Experimental |
| GBA (Gen 3) | FireRed, LeafGreen, Emerald, Ruby, Sapphire (US) | New: wild Pokemon, stats, types, abilities, evolutions and catch/EXP rates. Starters, trainers and movesets aren't included yet |

The GBA randomizer checks the ROM header and writes a new `<game> [Random <seed>].gba`. Your original file is never changed.

## Build from source

```
pip install -r requirements.txt
python PokeHub.py
```

Windows build: `build_windows.bat` (PyInstaller). Tests: `pip install -r requirements-dev.txt && pytest`.

MIT licensed. Not affiliated with Nintendo, Game Freak or The Pokemon Company.
