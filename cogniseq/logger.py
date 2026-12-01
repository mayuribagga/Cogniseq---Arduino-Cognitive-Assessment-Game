"""Record Cogniseq sessions from the Arduino over USB serial.

Usage:
    python -m cogniseq.logger --participant P01 --condition baseline
    python -m cogniseq.logger --port /dev/cu.usbmodem2101 --participant P01
    python -m cogniseq.logger --replay data/raw/P01_2025-11-23.log --participant P01

Writes (appending) to the data directory:
    sessions.csv   one row per game
    presses.csv    one row per button press (trial-level)
    raw/<participant>_<date>.log   every serial line, timestamped, for audit/replay
"""

from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path

from .protocol import PRESS_FIELDS, SESSION_FIELDS, ProtocolParser, Session

BAUD = 9600


def append_csv(path: Path, fields, rows) -> None:
    new = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if new:
            w.writeheader()
        w.writerows(rows)


def make_writer(data_dir: Path):
    def write(session: Session) -> None:
        s = session.summary()
        append_csv(data_dir / "sessions.csv", SESSION_FIELDS, [s])
        append_csv(data_dir / "presses.csv", PRESS_FIELDS, session.press_rows())
        lat = s["median_latency_ms"]
        print(f"  ✓ session {s['session_id']}: span {s['score']}, "
              f"{s['wrong_presses']} wrong, {s['timeouts']} timeouts, "
              f"median latency {lat if lat != '' else '–'} ms")
    return write


def find_port() -> str:
    from serial.tools import list_ports
    candidates = [p.device for p in list_ports.comports()
                  if any(k in (p.description or "") + (p.device or "")
                         for k in ("Arduino", "usbmodem", "ttyACM", "usbserial", "CH340"))]
    if not candidates:
        sys.exit("No Arduino found. Plug it in or pass --port (macOS: ls /dev/cu.*)")
    return candidates[0]


def run_live(parser: ProtocolParser, port: str, raw_path: Path) -> None:
    import serial  # pyserial

    raw_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Connecting to {port} @ {BAUD} baud …  (Ctrl+C to stop)")
    with serial.Serial(port, BAUD, timeout=1) as ser, raw_path.open("a") as raw:
        while True:
            line = ser.readline().decode("utf-8", errors="ignore").strip()
            if not line:
                continue
            raw.write(f"{datetime.now().isoformat(timespec='milliseconds')}\t{line}\n")
            raw.flush()
            if line.startswith(("READY", "GAME_START", "LEVEL,", "GAME_END")):
                print(f"  {line}")
            parser.feed(line)


def run_replay(parser: ProtocolParser, path: Path) -> int:
    """Re-process a raw log. Uses the logged timestamps so session times are
    the original ones, not 'now'."""
    stamp = {"t": datetime.now()}
    parser.clock = lambda: stamp["t"]
    n = 0
    for raw in path.read_text().splitlines():
        ts, _, line = raw.partition("\t")
        if not line:  # plain log without timestamps
            line = ts
        else:
            try:
                stamp["t"] = datetime.fromisoformat(ts)
            except ValueError:
                pass
        if parser.feed(line):
            n += 1
    return n


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--participant", default="anon",
                    help="de-identified participant code, e.g. P01 (never a name or MRN)")
    ap.add_argument("--condition", default="",
                    help="label for this block, e.g. baseline, pre-op, POD1-am")
    ap.add_argument("--port", help="serial port (auto-detected if omitted)")
    ap.add_argument("--data-dir", type=Path, default=Path("data"))
    ap.add_argument("--replay", type=Path, help="process a saved raw log instead of a live port")
    args = ap.parse_args(argv)

    parser = ProtocolParser(args.participant, args.condition,
                            on_session=make_writer(args.data_dir))
    if args.replay:
        n = run_replay(parser, args.replay)
        print(f"Replayed {n} session(s) from {args.replay}")
        return

    port = args.port or find_port()
    raw_path = args.data_dir / "raw" / f"{args.participant}_{datetime.now():%Y-%m-%d}.log"
    try:
        run_live(parser, port, raw_path)
    except KeyboardInterrupt:
        print("\nStopped. Incomplete games are not saved.")


if __name__ == "__main__":
    main()
