import pytest

from flowray.train import prepare, category

HEADER = " Flow Duration, Total Fwd Packets, Total Backward Packets, Label\n"


def test_mapping():
    labels = ["BENIGN", "FTP-Patator", "SSH-Patator", "DoS GoldenEye",
              "DoS Hulk", "DoS Slowhttptest", "DoS slowloris", "DDoS",
              " Web Attack – Brute Force ", "Web Attack � SQL Injection",
              "Web Attack - XSS", "Heartbleed", "Bot", "PortScan", "Infiltration"]
    assert list(map(category, labels)) == [0, 1, 1, 2, 2, 2, 2, 3, 4, 4, 4, 4, 5, 6, 7]


def test_cleaning(tmp_path, capsys):
    (tmp_path / "day.csv").write_text(HEADER + "1,2,0,Bot\ninf,1,0,BENIGN\n"
                                      "2,0,0,Bot\n,1,0,Bot\n")
    rows, labels = prepare(tmp_path)
    # Only the first flow has valid features. Its Bot label must stay
    # paired with it after the other rows are removed.
    assert rows.values.tolist() == [[1, 2, 0]]
    assert labels.tolist() == [5]
    assert "Dropped 3" in capsys.readouterr().out


@pytest.mark.parametrize("contents", [HEADER + "1,1,0,unknown\n", HEADER + "1,1,0,\n",
                                      "Label\nBENIGN\n"])
def test_reject_bad_data(tmp_path, contents):
    (tmp_path / "day.csv").write_text(contents)
    with pytest.raises(ValueError):
        prepare(tmp_path)


def test_training(trained):
    import joblib

    path, model, matrix = trained
    assert matrix.shape == (8, 8)
    # Each row sums to the number of true examples in that class.
    # The 20% test split gives 8 of 40 benign flows and 2 of 10 per other class.
    assert matrix.sum(axis=1).tolist() == [8] + [2] * 7
    assert model.class_weight == "balanced"
    assert joblib.load(path)["model"].classes_.tolist() == list(range(8))


def test_missing_classes(tmp_path):
    from flowray.train import train

    (tmp_path / "day.csv").write_text(HEADER + "1,2,0,Bot\n")
    with pytest.raises(ValueError, match="BENIGN"):
        train(tmp_path, tmp_path / "bad.joblib")
