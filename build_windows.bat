@echo off
python -m pip install -r requirements.txt pyinstaller || exit /b 1
python -m PyInstaller --noconfirm --clean --onefile --windowed --name PokeHub --paths pokehub/coop ^
  --hidden-import relay_server --hidden-import coop_logic --hidden-import coop_shared --hidden-import coop_data --hidden-import bdsp_coop_setup ^
  --collect-submodules bdsprand --collect-submodules ndsrand --collect-all UnityPy --collect-all archspec --collect-all ndspy --collect-all PIL --collect-all py7zr --collect-all pyzstd --collect-all pyppmd --collect-all pybcj --collect-all multivolumefile --collect-all inflate64 --collect-all Cryptodome --collect-all brotli --hidden-import PIL._tkinter_finder --collect-submodules pokehub ^
  --icon pokehub/assets/pokehub.ico --add-data "pokehub/assets;pokehub/assets" --add-data "pokehub/coop/payload;pokehub/coop/payload" --add-data "pokehub/coop/gba_overworld.lua;pokehub/coop" --add-data "pokehub/coop/nds_overworld.lua;pokehub/coop" PokeHub.py
