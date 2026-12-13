# Repository Guidelines

## MVP Scope

FlowRayAI classifies live traffic mirrored through a SPAN port or virtual
tap. Use Scapy in Python to capture packets, group them into bidirectional
flows, and extract features. Classify each completed flow with a scikit-learn
Random Forest trained on CIC-IDS2017. Print one prediction per flow to
standard output.

Keep live processing in one Python process. Train offline. Defer additional
models, capture engines, and message queues until needed.
The post-MVP dashboard is optional, localhost-only and in memory.

## Project Layout

- `flowray/capture.py` reads packets from the monitoring interface.
- `flowray/features.py` tracks flows and computes model inputs.
- `flowray/train.py` trains and saves the classifier and ordered feature names.
- `flowray/inference.py` loads the model once and predicts flow labels.
- `tests/` holds pytest tests and small synthetic fixtures.

Keep CIC-IDS2017 files in `data/` and trained artifacts in `models/`. Exclude
both directories and live packet captures from Git.

## Feature Consistency

Use only features that can be reproduced from live traffic. Match training
and inference column order, units, flow direction, and missing-value handling.
Reject incompatible inputs before prediction. Keep labels out of model inputs.

## Development and Testing

Use four-space indentation and `snake_case` for Python functions and modules.
Prefer small functions with explicit inputs.

**Always run `python -m pytest` from the repository root after modifying feature extraction or model inference code.** Report failures or skipped
checks. Test flow boundaries, reverse traffic, feature ordering, and
predictions using synthetic packets and a small model fixture. Tests should
run without a live interface or the full dataset.

## Contributions

Use short imperative commit subjects. In pull requests, summarize the change,
include test results, and flag any feature changes that require retraining.

## Milestone workflow

Follow SPEC.md in order. Run `python -m pytest` before each local commit.
Fix failures and rerun the full suite. Stage only milestone files, commit
with the specified subject, report the result and hash, then continue
automatically. Report skipped checks and never push.
