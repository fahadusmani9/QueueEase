"""Isolated 100-ticket practice. No database, phone numbers or live staff controls."""
from dataclasses import dataclass, field
from secrets import token_urlsafe
from threading import RLock
from time import monotonic

N = 100
TTL = 2 * 60 * 60
LIMIT = 32
MAX_TICKETS = 150


def sample_patient(number):
    if not 1 <= number <= MAX_TICKETS:
        raise ValueError('Invalid practice patient number')
    return f'{NAMES[(number-1)%len(NAMES)]} {number:03d}', f'PAT-{number:03d}', f'PHONE-SAMPLE-{number:03d}'
NAMES = ("Amina", "Hamza", "Sana", "Bilal", "Zoya", "Ali", "Hira", "Omar", "Maryam", "Zain")
STATES = {
    "waiting": ("Waiting", "انتظار میں"), "called": ("Called", "باری آ گئی"),
    "completed": ("Completed", "مکمل"), "missed": ("Missed", "باری چھوٹ گئی"),
}


@dataclass
class Run:
    visitor_prefix: str = field(default_factory=lambda: token_urlsafe(12))
    tickets: tuple = field(default_factory=lambda: tuple(token_urlsafe(9) for _ in range(N)))
    states: list = field(default_factory=lambda: ["waiting"] * N)
    created: float = field(default_factory=monotonic)
    current: int | None = None


class PracticeBank:
    def __init__(self):
        self._runs = {}
        self._visitors = {}
        self._lock = RLock()

    def _evict(self):
        now = monotonic()
        for key in [k for k, r in self._runs.items() if now - r.created >= TTL]:
            self._visitors.pop(self._runs.pop(key).visitor_prefix, None)

    def start(self):
        with self._lock:
            self._evict()
            if len(self._runs) >= LIMIT:
                return None
            key = token_urlsafe(18)
            run = Run()
            self._runs[key] = run
            self._visitors[run.visitor_prefix] = key
            return key

    def manager(self, key):
        with self._lock:
            self._evict()
            run = self._runs.get(key)
            return (run.current, tuple(run.states)) if run else None

    def advance(self, key, expected, action):
        with self._lock:
            self._evict()
            run = self._runs.get(key)
            if not run or run.current != expected or action not in ("next", "missed", "finish"):
                return False
            if run.current is None and action != "next":
                return False
            if run.current is None and "waiting" not in run.states:
                return False
            if run.current is not None:
                run.states[run.current - 1] = "missed" if action == "missed" else "completed"
                run.current = None
            if action != "finish" and "waiting" in run.states:
                ix = run.states.index("waiting")
                run.states[ix] = "called"
                run.current = ix + 1
            return True

    def issue(self, key):
        with self._lock:
            self._evict()
            run = self._runs.get(key)
            if not run or len(run.states) >= MAX_TICKETS:
                return None
            run.tickets += (token_urlsafe(9),)
            run.states.append("waiting")
            return len(run.states)

    def code(self, key, number):
        with self._lock:
            self._evict()
            run = self._runs.get(key)
            return f"{run.visitor_prefix}.{run.tickets[number-1]}" if run and 1 <= number <= len(run.states) else None

    def visitor(self, code):
        with self._lock:
            self._evict()
            prefix, separator, suffix = code.strip().partition(".")
            run = self._runs.get(self._visitors.get(prefix))
            if not separator or not run or suffix not in run.tickets:
                return None
            ix = run.tickets.index(suffix)
            state = run.states[ix]
            ahead = (sum(s == "waiting" for s in run.states[:ix]) + (run.current is not None)
                     if state == "waiting" else 0)
            return ix + 1, state, run.current, ahead
