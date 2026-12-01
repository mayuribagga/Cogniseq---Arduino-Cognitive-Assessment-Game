"""Parse the Cogniseq serial protocol into session and trial records.

The parser is hardware-free: feed it lines (from a live serial port or a saved
raw log) and it emits completed sessions. This keeps the logic unit-testable
and lets any recorded session be re-processed later.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Iterable, List, Optional

SESSION_FIELDS = [
    "session_id", "participant", "condition", "started_at", "ended_at",
    "hour", "score", "duration_s", "presses", "correct_presses",
    "wrong_presses", "timeouts", "retries_used", "mean_latency_ms",
    "median_latency_ms", "sd_latency_ms", "cv_latency", "firmware",
]

PRESS_FIELDS = [
    "session_id", "participant", "level", "step", "button", "correct",
    "latency_ms", "retry_attempt",
]


@dataclass
class Press:
    level: int
    step: int
    button: int
    correct: bool
    latency_ms: int
    retry_attempt: bool


@dataclass
class Session:
    session_id: str
    participant: str
    condition: str
    started_at: datetime
    firmware: str = ""
    ended_at: Optional[datetime] = None
    score: Optional[int] = None
    device_duration_ms: Optional[int] = None
    presses: List[Press] = field(default_factory=list)
    wrong_presses: int = 0
    timeouts: int = 0
    retries_used: int = 0

    def summary(self) -> dict:
        lat = [p.latency_ms for p in self.presses if p.correct]
        mean = statistics.fmean(lat) if lat else None
        sd = statistics.stdev(lat) if len(lat) >= 2 else None
        duration = (self.device_duration_ms / 1000 if self.device_duration_ms is not None
                    else (self.ended_at - self.started_at).total_seconds())
        return {
            "session_id": self.session_id,
            "participant": self.participant,
            "condition": self.condition,
            "started_at": self.started_at.isoformat(timespec="seconds"),
            "ended_at": self.ended_at.isoformat(timespec="seconds") if self.ended_at else "",
            "hour": self.started_at.hour,
            "score": self.score,
            "duration_s": round(duration, 2),
            "presses": len(self.presses),
            "correct_presses": sum(p.correct for p in self.presses),
            "wrong_presses": self.wrong_presses,
            "timeouts": self.timeouts,
            "retries_used": self.retries_used,
            "mean_latency_ms": _r(mean),
            "median_latency_ms": _r(statistics.median(lat) if lat else None),
            "sd_latency_ms": _r(sd),
            # Coefficient of variation: intra-individual variability in response
            # speed, normalised for overall speed.
            "cv_latency": round(sd / mean, 3) if sd is not None and mean else "",
            "firmware": self.firmware,
        }

    def press_rows(self) -> List[dict]:
        return [{
            "session_id": self.session_id,
            "participant": self.participant,
            "level": p.level,
            "step": p.step,
            "button": p.button,
            "correct": int(p.correct),
            "latency_ms": p.latency_ms,
            "retry_attempt": int(p.retry_attempt),
        } for p in self.presses]


def _r(x):
    return "" if x is None else round(x, 1)


class ProtocolParser:
    """Stateful line parser. Call feed() per line; finished sessions are
    passed to on_session and also returned."""

    def __init__(self, participant: str = "anon", condition: str = "",
                 on_session: Optional[Callable[[Session], None]] = None,
                 clock: Callable[[], datetime] = datetime.now):
        self.participant = participant
        self.condition = condition
        self.on_session = on_session
        self.clock = clock
        self.firmware = ""
        self.current: Optional[Session] = None
        self.in_retry = False
        self._counter = 0

    def feed(self, line: str) -> Optional[Session]:
        line = line.strip()
        if line.startswith("# CONDITION "):
            # Marker written into raw logs to relabel the following sessions.
            self.condition = line[len("# CONDITION "):].strip()
            return None
        if not line or line.startswith("#"):
            return None
        parts = line.split(",")
        kind, args = parts[0], parts[1:]
        handler = getattr(self, f"_on_{kind.lower()}", None)
        if handler is None:
            return None  # unknown or legacy line: ignore
        try:
            return handler(args)
        except (IndexError, ValueError):
            return None  # malformed line (e.g. serial noise): skip it

    def feed_all(self, lines: Iterable[str]) -> List[Session]:
        return [s for s in (self.feed(l) for l in lines) if s is not None]

    # -- handlers ----------------------------------------------------------
    def _on_hello(self, args):
        self.firmware = args[1] if len(args) > 1 else ""

    def _on_game_start(self, args):
        now = self.clock()
        self._counter += 1
        sid = f"{self.participant}-{now:%Y%m%d-%H%M%S}-{self._counter}"
        self.current = Session(sid, self.participant, self.condition, now,
                               firmware=self.firmware)
        self.in_retry = False

    def _on_level(self, args):
        self.in_retry = False

    def _on_press(self, args):
        if not self.current:
            return
        level, step, button, correct, latency = (int(a) for a in args[:5])
        self.current.presses.append(
            Press(level, step, button, bool(correct), latency, self.in_retry))

    def _on_miss(self, args):
        if not self.current:
            return
        reason, retry = args[1], int(args[2])
        if reason == "TIMEOUT":
            self.current.timeouts += 1
        else:
            self.current.wrong_presses += 1
        if retry:
            self.current.retries_used += 1
            self.in_retry = True

    def _on_game_end(self, args):
        if not self.current:
            return None
        s = self.current
        s.score = int(args[0])
        s.device_duration_ms = int(args[1])
        s.ended_at = self.clock()
        self.current = None
        if self.on_session:
            self.on_session(s)
        return s
