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
- **Co-op in 3 easy steps (no IPs to type)**: pick your platform, then **Create a Room** with a password to get an invite code like `POKE-XXXX-XXXX-XXXX-XXXX`, and your partner types that code and the password to **Join**. PokeHub finds your internet IP and tries to open the port automatically with UPnP. A wrong password is rejected right away. Manual IP/port is still under *Advanced & Tools*.
  - **Switch BDSP**: live overworld co-op (you see each other walking around Sinnoh), plus party, map, PC box, gifts, trades and Soul-Link.
  - **GBA (FireRed, LeafGreen, Emerald, Ruby, Sapphire US)**: a PokeHub Lua script for mGBA shares your live map, position and party. The Co-op sidebar shows a **live map radar** and your partner's party.
  - **DS (Gen 4/5 US)**: with DeSmuME, a Lua script draws your partner's marker and name tag on your screen when you're on the same map (live position is experimental, Platinum only so far). With melonDS you get live save-sync, party, Soul-Link and Wi-Fi trading/battling.
  - **Partner's party with pixel sprites** on every platform: each Pokemon shows its sprite, name, level, HP bar and a star if it's shiny.
- **One-click emulators**: official open-source melonDS and mGBA downloads. Existing Ryujinx, melonDS, DeSmuME, mGBA and VBA-M installs are found automatically.
- **Saves**: automatic backups before every session, plus restore and named slots (Switch, DS .sav/.dsv, GBA .sav/.srm).
- **Discord Rich Presence**: shows "Playing <game>" while you play. Turn it on and paste your Discord application ID in Settings > General.

- **Crash reports**: if PokeHub crashes, a crash log is saved to `PokeHub/logs` and sent automatically to the developer so it can be fixed. The report has the PokeHub version, OS, Python version, the page you were on and the error traceback. Your user name and home folder are removed first.

## New in v1.3

- **Continue Playing**: your most recent game sits at the top of the Library with a Resume button.
- **Trainer Card**: your partner's 8-slot gym badge case and party as pixel sprites (HP bars, shiny stars) in the Co-op page and the Now Playing sidebar.
- **Update notice**: PokeHub quietly checks GitHub and shows a small "Update available" pill when a new version is out.
- A custom app icon, colored randomizer presets and pixel Pokemon mascots.

## Co-op notes

- The mGBA and DeSmuME scripts only **read** game memory. They never write to your game or save.
- mGBA 0.10.5 can't load a script from the command line. PokeHub copies the script path to your clipboard, so load it with *Tools > Scripting > File > Load script*. In DeSmuME use *Tools > Lua Scripting > New Lua Script Window > Browse*.
- Seeing your partner as a real in-game sprite (inside the game world) is BDSP-only for now. On GBA it's the live radar, and on DS it's the on-screen marker.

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
