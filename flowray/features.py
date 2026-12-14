"""Bidirectional flow state in capture-time microseconds."""

from dataclasses import dataclass

from .capture import Packet


@dataclass
class Flow:
    first: Packet
    last_us: int
    # The first packet defines the forward direction and counts as packet one.
    forward: int = 1
    backward: int = 0

    def expired(self, now_us):
        # Close a flow after 30 seconds of silence or 120 seconds in total.
        return (now_us - self.last_us >= 30_000_000
                or now_us - self.first.time_us >= 120_000_000)


class FlowTable:
    def __init__(self):
        self.active = {}

    def add(self, packet):
        # Sorting lets a reply find the same flow. Keep the original packet
        # to tell which direction each packet travelled.
        key = (packet.protocol, *sorted((packet.source, packet.destination)))
        flow = self.active.get(key)
        if flow is None or flow.expired(packet.time_us):
            # The arriving packet starts a new flow. Return the previous one,
            # if any, so it can be classified separately.
            self.active[key] = Flow(packet, packet.time_us)
            return flow
        flow.last_us = max(flow.last_us, packet.time_us)
        if packet.source == flow.first.source:
            flow.forward += 1
        else:
            flow.backward += 1
        return None

    def expire(self, now_us):
        keys = [k for k, flow in self.active.items() if flow.expired(now_us)]
        return [self.active.pop(k) for k in keys]

    def flush(self):
        flows = list(self.active.values())
        self.active.clear()
        return flows


# Each feature is a number describing a flow. Training reads CSV columns
# in this order, and vector() must produce the same order for live traffic.
FEATURES = ("Flow Duration", "Total Fwd Packets", "Total Backward Packets")


def vector(flow):
    # A single packet has zero elapsed time, giving the vector (0, 1, 0).
    return (flow.last_us - flow.first.time_us, flow.forward, flow.backward)


def valid_rows(rows):
    """Return a boolean mask for numeric arrays in FEATURES order."""
    import numpy as np

    # Each row is one flow. all(axis=1) checks every feature in that row.
    # Times and counts must be finite whole numbers at least zero, and
    # column 1 must include the first forward packet.
    return (np.isfinite(rows).all(axis=1) & (rows >= 0).all(axis=1)
            & (np.floor(rows) == rows).all(axis=1) & (rows[:, 1] > 0))
