"""Bidirectional flow state in capture-time microseconds."""

from dataclasses import dataclass

from .capture import Packet


@dataclass
class Flow:
    first: Packet
    last_us: int
    forward: int = 1
    backward: int = 0

    def expired(self, now_us):
        return (now_us - self.last_us >= 30_000_000
                or now_us - self.first.time_us >= 120_000_000)


class FlowTable:
    def __init__(self):
        self.active = {}

    def add(self, packet):
        key = (packet.protocol, *sorted((packet.source, packet.destination)))
        flow = self.active.get(key)
        if flow is None or flow.expired(packet.time_us):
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
