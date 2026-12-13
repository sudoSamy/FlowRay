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


def run(interface, model, on_prediction=None):
    import sys
    from time import time_ns
    from .capture import capture
    from .features import FlowTable

    table = FlowTable()

    def emit(flow):
        try:
            label = predict(model, flow)
        except ValueError as error:
            print(error, file=sys.stderr)
            if on_prediction:
                on_prediction(flow, None)
            return
        packet = flow.first
        src, sport = packet.source
        dst, dport = packet.destination
        print(f"{src}:{sport} -> {dst}:{dport} {packet.protocol} {label}", flush=True)
        if on_prediction:
            on_prediction(flow, label)

    def consume(packet):
        completed = table.add(packet)
        if completed is not None:
            emit(completed)

    def tick():
        for flow in table.expire(time_ns() // 1000):
            emit(flow)

    try:
        capture(interface, consume, tick)
    except KeyboardInterrupt:
        pass
    finally:
        for flow in table.flush():
            emit(flow)


def main():
    import argparse
    from scapy.error import Scapy_Exception

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interface", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--dashboard", action="store_true")
    parser.add_argument("--dashboard-port", type=int, default=8000)
    args = parser.parse_args()
    try:
        model = load_model(args.model)
        if args.dashboard:
            from .web import serve
            with serve(args.interface, args.dashboard_port) as record:
                run(args.interface, model, record)
        else:
            run(args.interface, model)
    except (OSError, ValueError, Scapy_Exception, EOFError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
