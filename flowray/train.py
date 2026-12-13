"""Prepare CIC-IDS2017 machine-learning CSVs and train offline."""

import re

import pandas as pd

from .features import FEATURES, valid_rows

GROUPS = {
    "BENIGN": ("BENIGN",),
    "Brute Force": ("FTP-Patator", "SSH-Patator"),
    "DoS": ("DoS GoldenEye", "DoS Hulk", "DoS Slowhttptest", "DoS slowloris"),
    "DDoS": ("DDoS",),
    "Web Attack": ("Web Attack - Brute Force", "Web Attack - Sql Injection",
                   "Web Attack - XSS", "Heartbleed"),
    "Bot": ("Bot",),
    "PortScan": ("PortScan",),
    "Infiltration": ("Infiltration",),
}
CATEGORIES = dict(enumerate(GROUPS))
LABELS = {label.casefold(): i for i, group in CATEGORIES.items() for label in GROUPS[group]}


def category(label):
    text = " ".join(str(label).split()).casefold()
    text = re.sub(r"^web attack\s*[-–—�]\s*", "web attack - ", text)
    if text not in LABELS:
        raise ValueError(f"Unknown or empty label: {label!r}")
    return LABELS[text]


def prepare(directory):
    frames = []
    dropped = 0
    columns = [*FEATURES, "Label"]
    for path in sorted(directory.rglob("*.csv")):
        frame = pd.read_csv(path, encoding_errors="replace",
                            usecols=lambda name: name.strip() in columns)
        frame.columns = frame.columns.str.strip()
        missing = set(columns) - set(frame.columns)
        if missing:
            raise ValueError(f"{path}: missing {sorted(missing)}")
        labels = frame["Label"]
        codes = {label: category(label) for label in labels.unique()}
        rows = frame[list(FEATURES)].apply(pd.to_numeric, errors="coerce")
        keep = valid_rows(rows.to_numpy(dtype=float))
        dropped += int((~keep).sum())
        rows["Label"] = labels.map(codes)
        frames.append(rows.loc[keep])
    if not frames:
        raise ValueError(f"No CSV files in {directory}")
    data = pd.concat(frames, ignore_index=True)
    targets = data.pop("Label")
    print(f"Dropped {dropped} invalid rows")
    print(targets.value_counts().reindex(CATEGORIES, fill_value=0).rename(CATEGORIES))
    return data, targets
