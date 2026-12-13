# FlowRay2 — FlowRayAI intrusion detection system

FlowRayAI groups mirrored IPv4 TCP and UDP packets into bidirectional flows
and prints one prediction per completed flow. A Random Forest uses duration
and forward and reverse packet counts. See [SPEC.md](SPEC.md) for the eight
categories, feature definitions and milestone criteria.

## Set up and test

Run from the repository root. The tested environment uses Linux and Python
3.14 with venv and pip available.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest
```

Tests use synthetic packets and temporary CSVs. They require no capture
privileges or external dataset. Scapy queries local interfaces at import time,
so a sandbox that blocks Linux netlink sockets can prevent test collection.

## Train offline

Place the extracted CIC-IDS2017 MachineLearningCSV files under `data/`.
Include all days so the stratified training and test sets cover all eight
categories. Keep unrelated CSVs out of that directory.

```sh
python -m flowray.train --data data/ --model models/flowray.joblib
```

Review dropped rows, class counts, per-class recall, macro F1 and the confusion
matrix. Rows represent true classes and columns represent predictions in the
order listed in the spec. Training replaces the specified output file.

## Monitor an authorized mirror

Configure a SPAN port or virtual tap separately. Replace `eth1` with its
receiving interface and use an account with packet capture permissions.
Only load trusted local joblib files. Loading a malicious file can execute code.

```sh
python -m flowray.inference --interface eth1 --model models/flowray.joblib
```

A flow closes after 30 idle seconds or 120 total seconds. Press Ctrl+C to
flush remaining flows. Example output for a single completed flow follows.

```text
192.0.2.10:45231 -> 198.51.100.5:443 TCP BENIGN
```

## Validation status

Offline tests cover parsing, timeouts, label mapping, model training, reload,
and terminal output with a simulated capture source. Synthetic test results
do not measure detection accuracy.

- **Real dataset pending.** No CIC-IDS2017 CSVs were available. Run training
  on all days and record class counts, macro F1 and any zero-recall classes.
- **Live capture pending.** No authorized mirror was specified. Verify the
  expected endpoints and one output line per completed flow using known
  traffic on the mirror. Check shutdown flushing separately.

Three features can produce identical vectors for unrelated traffic. Treat
predictions as signals for review. Do not use them for automated blocking.
