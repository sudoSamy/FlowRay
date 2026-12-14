import pytest

from flowray.features import FEATURES
from flowray.train import GROUPS, train


# Tests that request "trained" get a real forest fitted to synthetic data.
@pytest.fixture
def trained(tmp_path):
    csv = tmp_path / "fixture.csv"
    with csv.open("w") as stream:
        print(*FEATURES, "Label", sep=",", file=stream)
        for i, labels in enumerate(GROUPS.values()):
            # Make BENIGN more common to exercise class imbalance. Repeating
            # one distinct pattern per class makes predictions easy to check,
            # but tells us little about accuracy on unfamiliar traffic.
            for _ in range(40 if i == 0 else 10):
                print(i * 1000, i + 1, i, labels[0], sep=",", file=stream)
    path = tmp_path / "models" / "fixture.joblib"
    model, matrix = train(tmp_path, path)
    return path, model, matrix
