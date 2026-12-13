"""Classify completed flows using a trusted local model bundle."""

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from .features import FEATURES, valid_rows, vector
from .train import CATEGORIES


def load_model(path):
    bundle = joblib.load(path)
    model = bundle.get("model") if isinstance(bundle, dict) else None
    if not (isinstance(model, RandomForestClassifier)
            and bundle.get("features") == FEATURES
            and bundle.get("categories") == CATEGORIES
            and tuple(getattr(model, "feature_names_in_", ())) == FEATURES
            and tuple(getattr(model, "classes_", ())) == tuple(CATEGORIES)):
        raise ValueError("Incompatible model, features or categories")
    return model


def predict(model, flow):
    values = vector(flow)
    if not valid_rows(np.asarray([values], dtype=float))[0]:
        raise ValueError("Invalid flow features")
    rows = pd.DataFrame([values], columns=FEATURES)
    return CATEGORIES[model.predict(rows)[0]]
