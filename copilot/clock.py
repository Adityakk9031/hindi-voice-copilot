"""Per-device clock sync (NTP-style) so every frame lands on one hub clock.

The hub sends ping{t0}; the phone answers pong{t0, tp} with its own clock;
the hub receives at t1.  offset = tp - (t0 + t1) / 2, and the sample with the
smallest round-trip time is the most trustworthy.  hub_time = phone_time - offset.
Any future sensor (IMU, depth, third camera) uses the same handshake.
"""
import time
from collections import deque


def now_ms() -> float:
    return time.time() * 1000.0


class ClockSync:
    def __init__(self, window: int = 30):
        self.samples: deque[tuple[float, float]] = deque(maxlen=window)  # (rtt, offset)

    def add(self, t0: float, tp: float, t1: float) -> None:
        self.samples.append((t1 - t0, tp - (t0 + t1) / 2.0))

    @property
    def offset_ms(self) -> float:
        if not self.samples:
            return 0.0
        return min(self.samples)[1]

    @property
    def rtt_ms(self) -> float:
        return min(self.samples)[0] if self.samples else float("nan")

    @property
    def uncertainty_ms(self) -> float:
        """Half the best round-trip: the worst-case error of the offset estimate."""
        return self.rtt_ms / 2.0

    def to_hub(self, phone_ms: float) -> float:
        return phone_ms - self.offset_ms
