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


def train(directory, output):
    import joblib
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.metrics import classification_report, confusion_matrix
    from sklearn.model_selection import train_test_split

    rows, labels = prepare(directory)
    ids = list(CATEGORIES)
    counts = labels.value_counts().reindex(ids, fill_value=0)
    rare = [CATEGORIES[i] for i in ids if counts[i] < 2]
    if rare:
        raise ValueError(f"Missing or insufficient examples: {rare}")
    x_train, x_test, y_train, y_test = train_test_split(
        rows, labels, stratify=labels, test_size=0.2, random_state=42)
    for name, part in (("train", y_train), ("test", y_test)):
        present = set(part)
        missing = [CATEGORIES[i] for i in ids if i not in present]
        if missing:
            raise ValueError(f"Missing from {name}: {missing}")

    model = RandomForestClassifier(n_estimators=100, class_weight="balanced", random_state=42)
    model.fit(x_train, y_train)
    predictions = model.predict(x_test)
    print(classification_report(y_test, predictions, labels=ids,
                                target_names=list(GROUPS), zero_division=0))
    matrix = confusion_matrix(y_test, predictions, labels=ids)
    print("Confusion matrix (true rows, predicted columns):")
    print(matrix)
    for i in ids:
        if matrix[i, i] == 0:
            print(f"Zero recall: {CATEGORIES[i]}")
    output.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(dict(model=model, features=FEATURES, categories=CATEGORIES), output)
    return model, matrix


def main():
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    args = parser.parse_args()
    try:
        train(args.data, args.model)
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
