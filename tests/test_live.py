from unittest.mock import Mock

from scapy.all import IP, UDP

from flowray import capture
from flowray.inference import run


def test_live_path(monkeypatch, trained, capsys):
    listener = Mock(closed=False)
    monkeypatch.setattr(capture.conf, "L2listen", lambda iface: listener)
    monkeypatch.setattr("time.time_ns", lambda: 31_000_000_000)
    frames = []
    # At the simulated tick (31 seconds), the first packet has been idle
    # for 30 seconds. The second flow is classified when capture stops.
    for second in (1, 32):
        frame = IP(src="192.0.2.1", dst="192.0.2.2") / UDP(sport=123, dport=456)
        frame.time = second
        frames.append(frame)

    def sniff(**kwargs):
        assert kwargs["opened_socket"] is listener
        assert not kwargs["store"] and kwargs["timeout"] == 1
        kwargs["prn"](frames.pop(0))
        if not frames:
            raise KeyboardInterrupt

    monkeypatch.setattr(capture, "sniff", sniff)
    run("fixture", trained[1])
    assert capsys.readouterr().out.splitlines() == [
        "192.0.2.1:123 -> 192.0.2.2:456 UDP BENIGN"
    ] * 2
    listener.close.assert_called_once()
