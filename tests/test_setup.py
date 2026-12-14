from importlib import import_module


def test_imports():
    # Check that the capture, data processing, training and model storage
    # libraries can load before trying the full pipeline.
    for name in ("flowray", "scapy.all", "pandas", "sklearn.ensemble", "joblib"):
        import_module(name)
