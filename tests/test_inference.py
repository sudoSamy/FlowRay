import joblib
import pytest

from flowray.capture import Packet
from flowray.features import Flow, FEATURES
from flowray.inference import load_model, predict
from flowray.train import CATEGORIES


def example(i):
    first = Packet(0, "UDP", ("192.0.2.1", 100), ("192.0.2.2", 200))
    # Recreate the feature pattern for class i from the fixture in conftest.py.
    return Flow(first, i * 1000, i + 1, i)


def test_round_trip(trained):
    path, original, _ = trained
    restored = load_model(path)
    for i, name in CATEGORIES.items():
        assert predict(original, example(i)) == predict(restored, example(i)) == name
    with pytest.raises(ValueError, match="Invalid"):
        predict(restored, example(-1))


def test_reject_incompatible(trained):
    path, model, _ = trained
    bundle = joblib.load(path)
    # Change one part of the saved bundle at a time to check that the
    # loader catches mismatches before any prediction.
    for change in (dict(features=FEATURES[::-1]), dict(categories={}), dict(model=None)):
        joblib.dump(bundle | change, path)
        with pytest.raises(ValueError, match="Incompatible"):
            load_model(path)
    model.classes_ = model.classes_[:-1]
    joblib.dump(bundle | dict(model=model), path)
    with pytest.raises(ValueError, match="Incompatible"):
        load_model(path)
