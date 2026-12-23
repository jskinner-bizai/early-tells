from __future__ import annotations

import argparse
import os
import sys
import webbrowser
from pathlib import Path

from .app import WINDOWS, Scout
from .feed import load_rounds, read_names
from .server import serve

HERE = Path(__file__).resolve().parent.parent


def main() -> int:
    parser = argparse.ArgumentParser(prog="earlytells", description="Find what gives away the site in the first seconds.")
    default = os.environ.get("STL_DATA_DIR", HERE.parent / "stl-hackathon-2026-grid-starter")
    parser.add_argument("--data", type=Path, default=Path(default), help="folder with the GRID starter data")
    parser.add_argument("--port", type=int, default=8321)
    parser.add_argument("--workers", type=int, default=None, help="processes used for the first read")
    parser.add_argument("--us", default="Cloud9", help="your own team, to see what you give away")
    parser.add_argument("--check", action="store_true", help="print the scorecard for every team and stop")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if not (args.data / "val" / "series.csv").is_file():
        print(f"No match data found in {args.data}.\nClone the starter repository next to this one, or set STL_DATA_DIR.", file=sys.stderr)
        return 2
    rounds = load_rounds(args.data, HERE / "cache", args.workers)
    scout = Scout(rounds, read_names(args.data), args.us)
    if args.check:
        for window in WINDOWS:
            s = scout.score(window)
            rate, usual = (100 * n / max(1, s["new_seen"]) for n in (s["new_hits"], s["new_expected"]))
            print(
                f"First {window} s: {s['tells']} tells. Newer matches: {s['new_hits']} of {s['new_seen']} right "
                f"({rate:.0f}%), usual site rate {usual:.0f}%. Held {s['held']}, weak {s['weak']}, failed {s['failed']}, unproven {s['unproven']}."
            )
        return 0
    server = serve(scout, args.port)
    address = f"http://127.0.0.1:{args.port}"
    print(f"Early Tells is running at {address}. Press Ctrl+C to stop.")
    if not args.no_browser:
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
