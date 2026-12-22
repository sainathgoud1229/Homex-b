# PS2 evaluation protocol

## Freeze the comparison

Keep the current ONNX weights, preprocessing, 1280 px upload setting, thresholds, Hungarian tracker and movement code fixed. Record Git revision, working-tree hashes, model hashes, input hashes and library versions. Step 51.5 remains a separate experiment. Keep past development clips out of the final test set. Run a clean baseline and each candidate on exactly the same held-out videos and hardware. Change one component at a time. Tune on validation participants only. Reserve a train split for any later training.

## Prepare the data

Only process authorised recordings. Keep names, video, labels, hashes and manifests private. Use opaque participant IDs stable across every recording, including everyone in multi-person clips. Keep all derivatives of one source and all participants connected by shared recordings together. A tracker ID cannot serve as a participant ID. Do not infer demographics from appearance.

Run from the project root with Python 3.12. Use a new private output directory for every run.

```bash
umask 077
mkdir -p outputs/ml_audit
D=$(mktemp -d outputs/ml_audit/run-XXXXXX)
python -B -m scripts.audit_ml_data > "$D/inventory.json"
# Populate "$D/manifest.csv" as described below before running this check.
python -B -m scripts.validate_ml_split "$D/inventory.json" "$D/manifest.csv"
```

Before the last command copy the matching starter manifest into the new directory. Add a row for every new recording. Use the relative file path and SHA-256 from the inventory. Set split to exclude, train, validation or test. Only set type to real after checking the source. Use semicolon-separated participant codes, one source_group code and descriptive camera, lighting, occlusion and movement tags. Mark permission, labels and identity_review verified only after checking them. Initial exclusion of development footage is intentional. The checker requires separate validation and test groups. Missing groups should fail. Run after any change to the inventory. A clean result only validates declared metadata.

The audit checks exact decoded BGR frame repeats and file hashes. Static scenes can legitimately repeat. Manually compare suspected trims, transcodes or crops. Brightness and detail summaries are descriptive. Inspect footage before inferring blur, lighting or occlusion. Do not drop an unobservable interval or silently replace it with zero movement.

## Build independent reference labels

Start with permitted adult volunteer recordings. Cover front, side and oblique views, varied lighting, distance, stationary periods, partial occlusion, repeated wrist/elbow movements, pauses, single lifts and incomplete cycles. Include two-person crossing, temporary disappearance and re-entry. Collect new participants if a condition occurs only in development footage. Review representation by distinct participant counts, not frame counts.

Annotate the original footage before viewing predictions. Use zero-based frame indices and source-relative timestamps. A second reviewer resolves uncertain labels. For each visible person record a persistent participant code, bounding box and joint coordinates in original pixels with visibility state. Record intervals of lost visibility separately. Annotate movement type, side, event boundaries, complete cycle boundaries, partial cycles and pauses. Agree on criteria for incorrect movements with the supervising reviewer. Check bounds, missing joints, duplicate keys, inconsistent identities, interval order and counts. Do not use detector output as reference labels.

## Comparison order

1. Pose. Map common anatomical joints, document left/right conventions, PCK normalisation and threshold, OKS scale and sigmas before scoring. Report visibility, missing predictions and per-joint pixel errors alongside PCK and OKS. Compare baseline, Full, Heavy and RTMPose separately. Defer fine-tuning.
2. Tracking. With fixed detections, score ID switches, IDF1, fragmentation, lost time and recovery. Review any cross-person trajectory. Compare ByteTrack or BoT-SORT only if justified.
3. Movement. Compare existing periodic analysis with a joint-angle phase method on the same trajectories. Use per-clip count MAE and separate event precision/recall, with a predeclared one-to-one matching rule and boundary errors. Report coverage and missed events during tracking loss separately.
4. Live. Log camera, processed and displayed FPS, dropped frames, median and p95 latency, CPU, peak memory and jitter. Repeat under one and several people and test disconnect recovery. Use a separate bounded-memory endurance harness for runs beyond the current 90-second capture limit.

Report per-participant results, failure examples and sample sizes. Keep the final test set sealed until methods and acceptance criteria are fixed.
