# FlowRayAI MVP Specification

## 1. Project overview

**Status — implemented with offline tests. Real-data and live checks remain pending.** FlowRayAI turns passively observed network traffic
into one classification per completed flow. The goal is to demonstrate an
end-to-end path from mirrored packets to eight readable traffic categories
using a model trained offline on CIC-IDS2017.

## 2. Scope

Monitor one authorized interface and classify IPv4 TCP and UDP flows. Report
predictions to the terminal. The MVP excludes traffic blocking, payload
inspection, packet storage, dashboards, databases, APIs and distributed workers.
Record scope changes here before adding infrastructure.

## 3. Architecture

```text
Offline   CIC-IDS2017 CSVs → clean and map labels → train and evaluate → model bundle
                                                                            ↓
Live      SPAN port or virtual tap → capture → flows → features → classifier → stdout
```

Run capture, aggregation and inference in one Python process. Share one ordered
feature definition and one category mapping between training and inference.

## 4. Technology stack

Use a project-local Python virtual environment. Use Scapy for packet capture,
pandas for CSV preparation, scikit-learn for training and metrics, joblib for
model persistence and pytest for tests.

## 5. Project structure

| Path | Responsibility |
| --- | --- |
| `flowray/capture.py` | Read the interface and extract packet metadata |
| `flowray/features.py` | Track flows and define ordered model inputs |
| `flowray/train.py` | Prepare data, map labels, train, evaluate and save |
| `flowray/inference.py` | Validate the bundle, run live processing and print predictions |
| `tests/` | Offline tests with synthetic packets and small fixtures |
| `data/`, `models/` | Local training CSVs and generated model bundles |

Exclude datasets, captures, credentials, virtual environments and generated
models from Git.

## 6. Traffic capture

Configure mirroring outside FlowRayAI. Require an explicit receiving interface.
Use Scapy without retaining packets. Read the capture timestamp, protocol,
source and destination IPs and ports. Skip fragmented, malformed and unsupported
packets. Report missing interfaces or insufficient permissions on stderr and
exit unsuccessfully.

## 7. Flow management

Group packets by protocol and the unordered pair of IP/port endpoints.
The first observed packet defines forward direction. Count reverse packets
in the same flow. Keep TCP and UDP separate.

Expire a flow after 30 seconds of inactivity or 120 seconds since its first
packet, whichever comes first. Check idle flows every second even during silence.
A packet at or beyond either deadline starts a new flow. Flush remaining flows
once on graceful shutdown. Release each completed flow after processing.

## 8. Feature extraction

Start with three CSV columns in the following order. Use the same names,
units and calculations for live predictions.

| CIC-IDS2017 column | Calculation |
| --- | --- |
| `Flow Duration` | Last minus first packet timestamp in integer microseconds |
| `Total Fwd Packets` | Count in the first observed direction |
| `Total Backward Packets` | Count in the opposite direction |

A single packet produces `[0, 1, 0]`. Two forward packets and one reverse
packet spanning 5 ms produce `[5000, 2, 1]`. Exclude addresses, identifiers
and labels from model inputs. Defer packet length statistics until their byte
counting rules can be verified against the training data. Retrain after any
feature change.

## 9. Dataset preparation

Read CIC-IDS2017 machine-learning CSVs from `data/`. Trim column names and
labels. Normalize whitespace and dash encoding in Web Attack labels before
exact matching. Reject missing columns and unknown or empty labels with a
diagnostic. Drop and count rows with missing, nonfinite, negative or fractional
feature values or zero forward packets. Report retained counts by category.

| ID | Output | Original labels after normalization |
| --- | --- | --- |
| 0 | BENIGN | BENIGN |
| 1 | Brute Force | FTP-Patator, SSH-Patator |
| 2 | DoS | DoS GoldenEye, DoS Hulk, DoS Slowhttptest, DoS slowloris |
| 3 | DDoS | DDoS |
| 4 | Web Attack | Web Attack - Brute Force, Web Attack - Sql Injection, Web Attack - XSS, Heartbleed |
| 5 | Bot | Bot |
| 6 | PortScan | PortScan |
| 7 | Infiltration | Infiltration |

Accept both `Sql Injection` and `SQL Injection` spellings in the Web Attack
label. Grouping Heartbleed under Web Attack is an MVP reporting convention.
Keep web brute force distinct from FTP and SSH brute force.

## 10. Model training

Command from the repository root:

```sh
python -m flowray.train --data data/ --model models/flowray.joblib
```

Use a stratified 80/20 train/test split. Fit a scikit-learn
`RandomForestClassifier` with 100 trees and `class_weight="balanced"`.
Set `random_state=42` for both split and classifier. Require all eight classes
in both partitions before training. Report missing classes on failure.

Report held-out precision, recall, F1 and support per class, macro F1 and an
8×8 confusion matrix in ID order. Flag zero-recall classes. Save the fitted
classifier, ordered feature names and ID-to-category mapping together.

## 11. Live inference

Command and example output:

```sh
python -m flowray.inference --interface eth1 --model models/flowray.joblib
```

```text
192.0.2.10:45231 -> 198.51.100.5:443 TCP BENIGN
```

Load a trusted local bundle once before capture. Fail startup if the model,
feature order, class IDs or category mapping are missing or incompatible.
Validate each vector using the training rules. Report invalid flows on stderr
and skip prediction. Print one line per valid completed flow in first-observed
direction. Never substitute BENIGN for an error.

## 12. Testing and acceptance

Run `python -m pytest` from the repository root after every feature extraction
or inference change and before each milestone commit. Use synthetic packets,
a controllable clock, small CSV fixtures and temporary models. The suite must
run without network privileges, live traffic or the full dataset.

Separately train on real CIC-IDS2017 CSVs, record metrics and verify predictions
on an authorized mirrored interface. Record unavailable checks as pending.
Passing offline tests alone does not establish live detection quality.

## 13. Development milestones

Complete one row at a time. Fix failures and rerun the full suite before
committing. Report skipped checks. Stage only milestone files, commit locally,
report the test result and commit hash, then automatically continue. Never
push or bypass a failing suite. Stop for blockers requiring user intervention.

| # | Acceptance check | Local commit subject |
| --- | --- | --- |
| 1 | Install dependencies in a fresh environment, pass an import smoke test and include SPEC.md, AGENTS.md, workflow rules and ignore patterns | Initialize FlowRayAI project |
| 2 | Parse synthetic TCP and UDP packets and skip unsupported packets | Implement packet capture |
| 3 | Verify reverse grouping, protocol separation, both timeout boundaries and shutdown flush | Implement network flow tracking |
| 4 | Match both example vectors exactly, including units and order | Implement flow feature extraction |
| 5 | Map all 15 labels to eight outputs, reject unknown labels and count dropped rows | Prepare eight-class CIC-IDS2017 dataset |
| 6 | Train on an imbalanced fixture, produce an 8×8 matrix and reload the bundle | Train eight-class Random Forest classifier |
| 7 | Preserve predicted categories across reload and reject reordered features | Implement multiclass flow inference |
| 8 | Feed synthetic packets through the live processing path and verify one line per valid flow | Integrate live traffic classification |
| 9 | Pass the full suite, document setup and both commands in README.md, and record real-data and live validation status | Validate and document MVP pipeline |

## 14. Limitations

Duration and counts alone may leave several categories indistinguishable.
Balanced weights cannot compensate for missing examples. A random split may
overestimate performance on unfamiliar networks. Packet loss, asymmetric
mirroring and differences in flow boundaries can change feature values.
Treat predictions as indications for review, never as proof of intrusion.

## 15. Optional local dashboard (post-MVP)

Extend MVP scope with a read-only FastAPI dashboard on 127.0.0.1:8000.
With --dashboard, run Uvicorn in a thread alongside capture. Preserve stdout
and model semantics. Publish completed predictions into synchronized memory,
keeping session counts, 300 seconds of trends and the latest 500 rows.
Send snapshots over SSE every second. Serve all assets locally. No database,
remote access, payload collection or capture controls.

| # | Acceptance check | Local commit subject |
| --- | --- | --- |
| 10 | Document architecture and install dependencies | Define real-time dashboard architecture |
| 11 | Verify bounded state and prediction events | Implement dashboard prediction state |
| 12 | Verify optional CLI, API and streaming | Integrate real-time dashboard server |
| 13 | Display metrics, charts and predictions | Build network monitoring dashboard |
| 14 | Verify filtering, pause and connection states | Add dashboard monitoring controls |
| 15 | Validate integration and document usage | Validate and document real-time dashboard |
