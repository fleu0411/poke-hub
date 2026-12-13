"""PokeHub entry point.  PokeHub.exe            -> window
PokeHub.exe --selftest -> checks the bundled randomizers + co-op payload, exit code 0 = OK
PokeHub.exe --relay [port] -> headless BDSP Co-op host server"""
import sys


def selftest():
    import json, os
    from pokehub import VERSION, coop, randomize as RZ, gba, art, embedder, emusettings, roomcoop, discord_rpc, ui  # noqa: F401
    import PIL.Image, py7zr  # noqa: F401
    o = RZ.bdsp_options({}, 1); n = RZ.nds_options({}, 1)
    info = {"version": VERSION, "coop": coop.VERSION, "payload": [(a, s) for a, s, _ in coop.payload_info()], "bdsp_code": o.code()[:12], "nds_seed": n.seed, "gba_games": sorted(gba.SUPPORTED), "lua": [len(__import__("pokehub.overworld", fromlist=["x"]).template(n)) for n in ("gba_overworld.lua", "nds_overworld.lua")], "art": art.render_cover("Pokemon Emerald", "gba", None, (64, 64)).size[0]}
    out = os.path.join(os.path.expanduser("~"), "PokeHub_selftest.json")
    with open(out, "w") as f: json.dump(info, f)
    print(json.dumps(info)); return 0


def main():
    if "--selftest" in sys.argv: sys.exit(selftest())
    if "--relay" in sys.argv:
        from pokehub import coop
        i = sys.argv.index("--relay"); port = int(sys.argv[i + 1]) if len(sys.argv) > i + 1 else 27015
        coop.relay_server.serve("0.0.0.0", port); return
    from pokehub.gui import main as gui_main
    gui_main()


if __name__ == "__main__":
    main()
