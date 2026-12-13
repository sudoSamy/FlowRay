import pytest

from flowray.features import FEATURES
from flowray.train import GROUPS, train


@pytest.fixture
def trained(tmp_path):
    csv = tmp_path / "fixture.csv"
    with csv.open("w") as stream:
        print(*FEATURES, "Label", sep=",", file=stream)
        for i, labels in enumerate(GROUPS.values()):
            for _ in range(40 if i == 0 else 10):
                print(i * 1000, i + 1, i, labels[0], sep=",", file=stream)
    path = tmp_path / "models" / "fixture.joblib"
    model, matrix = train(tmp_path, path)
    return path, model, matrix
