@echo off
python -m pip install -r requirements.txt pyinstaller || exit /b 1
python -m PyInstaller --noconfirm --clean --onefile --windowed --name PokeHub --paths pokehub/coop ^
  --hidden-import relay_server --hidden-import coop_logic --hidden-import coop_shared --hidden-import coop_data --hidden-import bdsp_coop_setup ^
  --collect-submodules bdsprand --collect-submodules ndsrand --collect-all UnityPy --collect-all archspec --collect-all ndspy ^
  --add-data "pokehub/coop/payload;pokehub/coop/payload" PokeHub.py
