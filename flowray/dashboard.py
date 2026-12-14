"""Bounded session statistics shared by capture and the dashboard."""

from collections import deque
from threading import Lock
from time import monotonic, time

from .train import CATEGORIES


class Dashboard:
    def __init__(self, interface, clock=monotonic):
        self.interface = interface
        self.clock = clock
        self.start = clock()
        self.lock = Lock()
        # Recent examples and trends have fixed limits. Class totals cover
        # the entire session, including predictions that have scrolled away.
        self.rows = deque(maxlen=500)
        self.buckets = deque(maxlen=300)
        self.counts = dict.fromkeys(CATEGORIES.values(), 0)
        self.total = self.skipped = 0
        self.active = False

    def set_active(self, active):
        with self.lock:
            self.active = active

    def record(self, flow, label):
        with self.lock:
            # A skipped flow has no prediction and belongs to no class.
            if label is None:
                self.skipped += 1
                return
            second = int(self.clock() - self.start)
            if not self.buckets or self.buckets[-1][0] != second:
                # Each second stores elapsed time, benign count and all other
                # predictions combined. These counts describe model output.
                self.buckets.append([second, 0, 0])
            self.buckets[-1][1 if label == "BENIGN" else 2] += 1
            self.counts[label] += 1
            self.total += 1
            packet = flow.first
            self.rows.appendleft(dict(
                sequence=self.total, timestamp=time(), source=packet.source,
                destination=packet.destination, protocol=packet.protocol,
                category=label, duration_us=flow.last_us - packet.time_us,
                forward=flow.forward, backward=flow.backward,
            ))

    def snapshot(self):
        with self.lock:
            # Copy the counters and rows together so a new prediction cannot
            # appear in one part of the snapshot but be missing from another.
            uptime = int(self.clock() - self.start)
            buckets = {t: (b, s) for t, b, s in self.buckets}
            result = dict(interface=self.interface, uptime=uptime, active=self.active,
                          total=self.total, skipped=self.skipped,
                          counts=self.counts.copy(), rows=list(self.rows))
        result["trend"] = [buckets.get(t, (0, 0)) for t in range(uptime - 299, uptime + 1)]
        # Use the last complete second because the current one is still filling.
        result["rate"] = sum(result["trend"][-2])
        return result
