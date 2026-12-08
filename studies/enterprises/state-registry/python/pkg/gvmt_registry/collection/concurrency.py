"""Bounded PID admission for independent publisher jobs, not per-host traffic."""

from dataclasses import dataclass
from math import isfinite


@dataclass
class ThroughputController:
    maximum: int
    limit: int = 2
    previous_rate: float | None = None
    previous_error: float = 0
    integral: float = 0

    def __post_init__(self):
        if self.maximum < 1:
            raise ValueError("The worker ceiling must be positive.")
        self.limit = min(self.limit, self.maximum)

    def observe(self, rows_per_second: float, *, congested: bool = False) -> int:
        """Respond to relative throughput loss and probe when gains flatten."""
        if congested:
            self.limit = max(1, self.limit // 2)
            self.previous_rate = None
            self.previous_error = self.integral = 0
            return self.limit
        if not isfinite(rows_per_second) or rows_per_second <= 0:
            return self.limit
        baseline = self.previous_rate or rows_per_second
        error = max(-1.0, min(1.0, (rows_per_second - baseline) / baseline))
        # Aim for at most 5% degradation between samples. Flat or better
        # samples permit a one-slot probe; substantial regressions step down.
        error += 0.05
        derivative = error - self.previous_error
        candidate_integral = max(-0.5, min(0.5, self.integral + error))
        output = 2.6 * error + 0.35 * candidate_integral + 0.2 * derivative
        step = max(-2, min(1, round(output)))
        if step == 0 and error >= 0:
            step = 1
        requested = self.limit + step
        self.limit = min(self.maximum, max(1, requested))
        self.integral = candidate_integral if requested == self.limit else 0
        self.previous_error = error
        self.previous_rate = rows_per_second
        return self.limit
