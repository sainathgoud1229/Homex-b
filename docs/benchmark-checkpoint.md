# Pose and front-raise evaluation · Steps 2 through 2.4

**Decision — keep the [submitted MediaPipe baseline](https://github.com/sainathgoud1229/Homex-b/commit/a15ea3e83376d56f3f595cad54c679a3343245b1).** The alternative detector warrants another controlled test. Neither wrist variant improved recall. These experiments ran offline and did not change the application.

## Dataset audit

- [COCO](https://cocodataset.org/) validation data comprised 140 verified images. The 44-image challenge set below was separate from the earlier 96 images. No matching training image or Flickr ID was found. Persistent participant IDs were unavailable.
- The [RepCountA](https://github.com/SvipRepetitionCounting/TransRAC) split manifest had no shared video IDs across 758 training, 131 validation and 152 test entries. Filename prefixes overlap and cannot prove participant identity. Within validation, two clips shared 198 consecutive frames and were grouped as one source. The 23 exercise clips used here belong to 22 provisional source groups.
- The [processed KiMoRe angle data](https://github.com/YattaHab/KiMoRe_standardized_datasets) had 382 recordings and 78 subject codes. The proposed 46/16/16 split had no shared subject codes, source names or angle-series hashes. There were 241 timing or frame breaks across 196 recordings. This previously inspected data tests the split procedure only.

## Full-image pose benchmark

All pipelines received the same 44 images with 96 labelled people and 1,222 visible joints. Selection balanced single and multiple people and included raised and lowered wrists. Each comparison changed one stage and its input adapter. The earlier 97.71% PCK used supplied person crops and is a separate experiment.

| Detector and pose estimator | People matched | Visible PCK | Matched OKS | Mean usable error | Unmatched poses |
| --- | ---: | ---: | ---: | ---: | ---: |
| MediaPipe and MediaPipe ONNX | 42 | 35.27% | 0.6382 | 24.76 px | 3 |
| MediaPipe and RTMPose-M | 44 | 39.77% | 0.8597 | 6.83 px | 3 |
| YOLOX-Tiny and RTMPose-M | 90 | 88.38% | 0.9108 | 4.36 px | 38 |

One-to-one matching required box IoU of at least 0.30. PCK counts a visible joint as correct within 10% of the longer reference box side. Missed people and missing predictions count as misses. OKS averages labelled joints for matched people. Pixel error uses available visible joints only. Of 38 unmatched outputs, 28 matched additional person boxes without joint labels. Ten remain unresolved.

The paired PCK gains were 4.50 and 48.61 percentage points. The respective 95% bootstrap intervals were 1.45–7.63 and 38.79–57.62 points over 5,000 stratified image resamples. These intervals describe image variation only.

## Front-raise experiment

The same 23 clips supplied 5,300 sampled frames, of which 3,819 passed common eligibility checks. Tracking, sampling, thresholds and timing stayed fixed. First substitute the wrist for the elbow in the shoulder angle. Then require both wrists to meet the phase conditions together.

| Signal | Usable samples | Predictions | Matches | Precision | Recall | F1 | Count MAE per clip |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Right elbow baseline | 3,402 | 5 | 2 | 40.00% | 1.92% | 3.67% | 4.48 |
| Right wrist | 3,418 | 10 | 2 | 20.00% | 1.92% | 3.51% | 4.26 |
| Both wrists | 2,679 | 6 | 2 | 33.33% | 1.92% | 3.64% | 4.43 |

**These scores measure agreement with public interval ends.** There were 104 source intervals in 19 exercise clips and four zero-target controls. Matching was one-to-one within 0.50 seconds per clip. Every rule triggered twice on controls. Both baseline matches came from a clip flagged for possible lateral lifts. The source labels and the separate AI draft cannot establish accuracy for synchronized forward raises.

Before drawing conclusions about unseen people, obtain verified participant-disjoint RGB footage and independently reviewed returns. Investigate interruptions in tracking and missing landmarks before tuning thresholds.

### Reproduce the comparison

From the repository root, run the 14 rule tests with Python 3.12. The second command recomputes the table from the extracted Step 2.4 research package using only signals.json, video_audit.csv and cycle_inventory.csv. Supply the local path to that directory. No videos, individual annotations or cached signals are included in this commit.

```bash
python -B -m unittest scripts.benchmarks.front_raise.test_rules
python -B -m scripts.benchmarks.front_raise.compare /path/to/extracted/step2_4
```

## Per-joint pose results

Each cell shows PCK in percent and mean usable error in pixels. The visible count is the PCK denominator.

| Joint | Visible | MediaPipe baseline | MediaPipe + RTMPose | YOLOX + RTMPose |
| --- | ---: | ---: | ---: | ---: |
| Nose | 72 | 47.22% / 13.64 | 44.44% / 6.24 | 93.06% / 2.35 |
| Left eye | 65 | 43.08% / 10.78 | 41.54% / 5.94 | 89.23% / 2.17 |
| Right eye | 67 | 47.76% / 13.43 | 46.27% / 6.04 | 94.03% / 2.27 |
| Left ear | 55 | 43.64% / 17.57 | 45.45% / 3.92 | 89.09% / 2.70 |
| Right ear | 56 | 42.86% / 15.29 | 37.50% / 3.53 | 91.07% / 3.42 |
| Left shoulder | 92 | 38.04% / 18.51 | 38.04% / 7.50 | 86.96% / 4.75 |
| Right shoulder | 89 | 40.45% / 20.40 | 40.45% / 6.17 | 92.13% / 4.43 |
| Left elbow | 86 | 29.07% / 27.85 | 40.70% / 8.67 | 86.05% / 4.99 |
| Right elbow | 84 | 30.95% / 30.61 | 39.29% / 9.00 | 89.29% / 4.63 |
| Left wrist | 81 | 30.86% / 29.16 | 38.27% / 6.38 | 80.25% / 4.99 |
| Right wrist | 83 | 31.33% / 33.87 | 42.17% / 5.25 | 86.75% / 5.61 |
| Left hip | 80 | 35.00% / 30.97 | 40.00% / 9.65 | 81.25% / 6.52 |
| Right hip | 80 | 33.75% / 32.21 | 38.75% / 9.81 | 87.50% / 7.68 |
| Left knee | 62 | 29.03% / 33.04 | 40.32% / 6.18 | 93.55% / 4.00 |
| Right knee | 63 | 28.57% / 32.43 | 41.27% / 6.63 | 88.89% / 4.05 |
| Left ankle | 52 | 25.00% / 32.59 | 32.69% / 6.22 | 90.38% / 3.77 |
| Right ankle | 55 | 21.82% / 34.54 | 25.45% / 6.15 | 87.27% / 4.14 |

[Continue to the pose, front-raise and tracking experiments through Step 3.6](tracking-checkpoint.md).
