"""Adapter-level decisions only. No HA or Bluetooth side effects."""
from collections import deque
from dataclasses import dataclass
from typing import NamedTuple


class Sample(NamedTuple):
    failed: int
    completed: int
    started: float | None = None


@dataclass
class Monitor:
    threshold: int = 6
    window: int = 900
    grace: int = 300

    def __post_init__(self):
        self.previous: Sample | None = None
        self.failures: deque[tuple[float, int]] = deque()
        self.stalled = False
        self.missing_since: float | None = None
        self.missing_kind: str | None = None

    def update(self, now: float, sample: Sample | None, problem="unavailable") -> set[str]:
        """Return active issues. Time is monotonic, in seconds."""
        issues = set()
        if sample is None:
            if self.missing_since is None or problem != self.missing_kind:
                self.missing_since = now
                self.missing_kind = problem
            if now - self.missing_since >= self.grace:
                issues.add(problem)
                self.previous = None
                self.failures.clear()
        else:
            self.missing_since = self.missing_kind = None
            prev = self.previous
            self.previous = sample
            if (prev is None or sample.started != prev.started
                    or sample.failed < prev.failed or sample.completed < prev.completed):
                # Old failures in the first sample are never evidence of a new outage.
                self.failures.clear()
                if sample.completed > 0 and prev is not None and sample.started != prev.started:
                    self.stalled = False
            elif sample.completed > prev.completed:
                # A mixed polling interval counts as success to avoid false alarms.
                self.failures.clear()
                self.stalled = False
            else:
                while self.failures and self.failures[0][0] <= now - self.window:
                    self.failures.popleft()
                if sample.failed > prev.failed:
                    self.failures.append((now, sample.failed - prev.failed))
                if sum(n for _, n in self.failures) >= self.threshold:
                    self.stalled = True
        if self.stalled:
            issues.add("connections")
        return issues
