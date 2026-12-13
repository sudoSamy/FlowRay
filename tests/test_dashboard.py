from flowray.capture import Packet
from flowray.dashboard import Dashboard
from flowray.features import Flow


def test_session():
    second = 0
    state = Dashboard("test", lambda: second)
    flow = Flow(Packet(0, "TCP", ("a", 1), ("b", 2)), 10)
    for second in range(501):
        state.record(flow, "BENIGN")
    state.record(flow, None)
    snap = state.snapshot()
    assert snap["total"] == snap["counts"]["BENIGN"] == 501
    assert snap["skipped"] == snap["rate"] == 1
    assert len(snap["rows"]) == 500
    assert snap["rows"][-1]["sequence"] == 2
    assert snap["trend"] == [(1, 0)] * 300
    second += 300
    assert state.snapshot()["trend"] == [(0, 0)] * 300
