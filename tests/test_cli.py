import sys

import pytest

from flowray import capture, inference, train
from flowray.capture import Packet


def test_training_to_terminal(tmp_path, monkeypatch, capsys):
    source = tmp_path / "input"
    source.mkdir()
    csv = source / "day.csv"
    csv.write_text("Flow Duration,Total Fwd Packets,Total Backward Packets,Label\n"
                   + "".join(f"{i * 1000},{i + 1},{i},{group[0]}\n" * 10
                             for i, group in enumerate(train.GROUPS.values())))
    model = str(tmp_path / "model.joblib")
    monkeypatch.setattr(sys, "argv", ["train", "--data", str(source), "--model", model])
    train.main()
    metrics = capsys.readouterr().out
    assert "macro avg" in metrics and "Confusion matrix" in metrics

    original_capture = capture.capture

    # These packets produce (1000, 2, 1), the pattern assigned to Brute Force
    # in the synthetic CSV above. The label comes from that example.
    def feed(interface, consume, tick):
        assert interface == "fixture"
        a, b = ("192.0.2.1", 123), ("192.0.2.2", 80)
        consume(Packet(0, "TCP", a, b))
        consume(Packet(500, "TCP", b, a))
        consume(Packet(1000, "TCP", a, b))

    monkeypatch.setattr(capture, "capture", feed)
    monkeypatch.setattr(sys, "argv", ["inference", "--interface", "fixture", "--model", model])
    inference.main()
    assert capsys.readouterr().out == "192.0.2.1:123 -> 192.0.2.2:80 TCP Brute Force\n"

    def denied(**kwargs):
        raise PermissionError("Capture denied")

    monkeypatch.setattr(capture, "capture", original_capture)
    monkeypatch.setattr(capture.conf, "L2listen", denied)
    with pytest.raises(SystemExit) as result:
        inference.main()
    assert result.value.code != 0
    assert "Capture denied" in capsys.readouterr().err
