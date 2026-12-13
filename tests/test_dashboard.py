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


def test_api():
    import asyncio
    from threading import Event
    from fastapi.testclient import TestClient
    from flowray.web import create_app, events

    state = Dashboard("test")
    stop = Event()
    with TestClient(create_app(state, stop), base_url="http://localhost") as client:
        assert client.get("/api/snapshot").json()["rows"] == []
        assert client.get("/api/health").json()["interface"] == "test"
        assert client.get("/api/health", headers={"host": "example.org"}).status_code == 400
    assert asyncio.run(anext(events(state, stop))).startswith("data: ")
