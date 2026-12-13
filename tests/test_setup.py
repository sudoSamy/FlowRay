from importlib import import_module


def test_imports():
    for name in ("flowray", "scapy.all", "pandas", "sklearn.ensemble", "joblib"):
        import_module(name)
