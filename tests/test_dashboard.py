from flowray.capture import Packet
from flowray.dashboard import Dashboard
from flowray.features import Flow


def test_session():
    second = 0
    state = Dashboard("test", lambda: second)
    flow = Flow(Packet(0, "TCP", ("a", 1), ("b", 2)), 10)
    # Advance a simulated clock past the 500-row limit. Earlier predictions
    # should still contribute to the session total.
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
    import httpx
    from flowray.web import create_app, events

    state = Dashboard("test")
    stop = Event()

    async def check():
        transport = httpx.ASGITransport(app=create_app(state, stop))
        async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
            assert (await client.get("/api/snapshot")).json()["rows"] == []
            assert (await client.get("/api/health")).json()["interface"] == "test"
            assert (await client.get("/", headers={"host": "example.org"})).status_code == 400
            assert "Network monitor" in (await client.get("/")).text
        stream = events(state, stop)
        assert (await anext(stream)).startswith("data: ")
        await stream.aclose()

    asyncio.run(check())


def test_slow_reader_and_reconnect():
    import asyncio
    import json
    from threading import Event
    from flowray.web import events

    async def check():
        state = Dashboard("fixture")
        stop = Event()
        slow = events(state, stop)
        await anext(slow)
        flow = Flow(Packet(0, "UDP", ("a", 1), ("b", 2)), 10)
        for _ in range(100_000):
            state.record(flow, "Brute Force")
        fresh = events(state, stop)
        data = json.loads((await anext(fresh)).removeprefix("data: "))
        assert data["counts"]["Brute Force"] == 100_000
        assert len(data["rows"]) == 500
        assert data["rows"][0]["sequence"] == 100_000
        await slow.aclose()
        await fresh.aclose()

    asyncio.run(check())


def test_dashboard_cli(trained, monkeypatch, capsys):
    import sys
    from contextlib import contextmanager
    from flowray import capture, inference, web

    state = Dashboard("fixture")

    @contextmanager
    def serve(interface, port):
        assert (interface, port) == ("fixture", 8042)
        yield state.record

    def feed(interface, consume, tick):
        consume(Packet(0, "UDP", ("a", 1), ("b", 2)))
        consume(Packet(0, "TCP", ("a", 1), ("b", 2)))

    # Simulate one valid prediction and one rejected flow to check how
    # each reaches the terminal and dashboard.
    def classify(model, flow):
        if flow.first.protocol == "TCP":
            raise ValueError("Invalid flow features")
        return "BENIGN"

    monkeypatch.setattr(web, "serve", serve)
    monkeypatch.setattr(capture, "capture", feed)
    monkeypatch.setattr(inference, "load_model", lambda path: trained[1])
    monkeypatch.setattr(inference, "predict", classify)
    monkeypatch.setattr(sys, "argv", ["inference", "--interface", "fixture",
                                    "--model", "fixture", "--dashboard",
                                    "--dashboard-port", "8042"])
    inference.main()
    output = capsys.readouterr()
    assert output.out == "a:1 -> b:2 UDP BENIGN\n"
    assert "Invalid flow features" in output.err
    assert state.snapshot()["total"] == state.snapshot()["skipped"] == 1
