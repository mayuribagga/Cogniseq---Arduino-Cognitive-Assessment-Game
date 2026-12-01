"""Generate a SIMULATED raw serial log, for demoing the pipeline without hardware.

The simulated participant has a baseline block and an "inattentive" block with
shorter span, slower and more variable responses, and occasional lapses
(timeouts). Parameters are illustrative only; they are not fitted to patient data.

    python -m cogniseq.simulate --out data/raw/SIM01.log
    python -m cogniseq.logger --replay data/raw/SIM01.log --participant SIM01 --data-dir data/demo
"""

from __future__ import annotations

import argparse
import math
import random
from datetime import datetime, timedelta
from pathlib import Path

PROFILES = {
    #             span  latency_ms  log-sd  lapse_p
    "baseline":  (9.0,  650,        0.25,   0.005),
    "inattentive": (5.5, 1100,      0.55,   0.06),
}


def simulate_game(rng: random.Random, span: float, lat: float, sd: float, lapse: float):
    """Yield (offset_ms, line) for one game."""
    t = 0
    yield t, "GAME_START"
    level = 0
    while True:
        level += 1
        allowed = 10000 + 5000 * level
        yield t, f"LEVEL,{level},{allowed}"
        t += level * 750
        yield t, f"SEQ,{level},{level * 750}"
        retry_used = False
        step = 1
        # probability of recalling this level, falling off around `span`
        p_ok = 1 / (1 + math.exp(1.6 * (level - span)))
        while step <= level:
            if rng.random() < lapse:
                t += allowed
                yield t, f"MISS,{level},TIMEOUT,{0 if retry_used else 1}"
                if retry_used:
                    yield t, f"GAME_END,{level - 1},{t}"
                    return
                retry_used, step = True, 1
                t += level * 750
                continue
            latency = int(rng.lognormvariate(math.log(lat), sd))
            t += latency
            correct = rng.random() < p_ok ** (1 / level)
            yield t, f"PRESS,{level},{step},{rng.randrange(4)},{int(correct)},{latency}"
            if not correct:
                yield t, f"MISS,{level},WRONG,{0 if retry_used else 1}"
                if retry_used:
                    yield t, f"GAME_END,{level - 1},{t}"
                    return
                retry_used, step = True, 1
                t += level * 750
                continue
            step += 1
        yield t, f"LEVEL_DONE,{level},{int(retry_used)}"
        t += 1500


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=Path("data/raw/SIM01.log"))
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args(argv)

    rng = random.Random(args.seed)
    # (condition label, profile, start time, games)
    blocks = [
        ("baseline", "baseline", datetime(2025, 11, 20, 10, 0), 6),
        ("baseline", "baseline", datetime(2025, 11, 20, 15, 0), 6),
        ("POD1-am", "baseline", datetime(2025, 11, 22, 9, 0), 6),
        ("POD1-pm", "inattentive", datetime(2025, 11, 22, 18, 0), 6),
        ("POD2-am", "baseline", datetime(2025, 11, 23, 9, 30), 6),
    ]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w") as f:
        f.write(f"{blocks[0][2].isoformat()}\t# SIMULATED DATA - not from a real participant\n")
        f.write(f"{blocks[0][2].isoformat()}\tHELLO,cogniseq,sim\n")
        for label, profile, start, games in blocks:
            f.write(f"{start.isoformat()}\t# CONDITION {label}\n")
            t0 = start
            for _ in range(games):
                last = 0
                for off, line in simulate_game(rng, *PROFILES[profile]):
                    f.write(f"{(t0 + timedelta(milliseconds=off)).isoformat(timespec='milliseconds')}\t{line}\n")
                    last = off
                t0 += timedelta(milliseconds=last + 30000)
    print(f"Wrote simulated log to {args.out}")


if __name__ == "__main__":
    main()
