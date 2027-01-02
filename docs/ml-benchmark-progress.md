# Pose, tracking and camera benchmark progress

This update continues the [tracking checkpoint](tracking-checkpoint.md) through Step 8 and the partial Step 9 camera benchmark. The application still uses MediaPipe ONNX. The comparisons below are development experiments. None establishes accuracy on unseen participants.

## Full-image pose estimation

The Step 8 run used the same 140 COCO development images, 337 selected people and 3,834 visible reference joints for all three pipelines. The comparison changed the pose estimator and its input adapter first, then the detector and crop adapter. Each pipeline used its own predictions for matching at a minimum bounding-box IoU of 0.30.

| Detector and pose model | Matched people | Visible PCK | Matched OKS | Available joint error | Unmatched poses |
| --- | ---: | ---: | ---: | ---: | ---: |
| MediaPipe and MediaPipe ONNX | 113 / 337 | 31.85% | 0.6618 | 19.40 px | 14 |
| MediaPipe and RTMPose-M | 124 / 337 | 35.81% | 0.8605 | 6.37 px | 10 |
| YOLOX-Tiny and RTMPose-M | 302 / 337 | 85.71% | 0.8924 | 4.15 px | 118 |

PCK counts visible joints within 10% of the longer reference box dimension. Missing predictions count as misses. OKS averages over matched people. Mean pixel error uses available predictions, so its denominator changes. For the 1,240 joints available to both pose models with the MediaPipe detector, mean error decreased from 15.86 to 5.58 pixels.

YOLOX-Tiny with RTMPose-M had the highest PCK. Review the 118 unmatched poses for duplicates, incorrect detections and people outside the labelled subset. This experiment does not measure the candidate pipeline's webcam speed.

## Tracking and front raises

- On two labelled TUD sequences, median velocity prediction increased IDF1 from 62.72% to 68.89%. ID switches fell from 31 to 29, but switches during overlaps remained at 25. Same-ID returns after gaps fell from 29 to 28 out of 47.
- Across 23 exercise clips, preserving movement state through a single quality rejection raised timestamp-match F1 from 3.67% to 12.07%. Control outputs rose from two to three. Missing angles remained missing.
- The 104 source endpoints span multiple movements. Of seven matches, only one came from a likely front-raise clip, five came from likely side raises or fly movements and one came from an overhead variation. These categories came from an AI screen. The timestamp score cannot establish front-raise accuracy.
- Neither the parallel-arm nor the distance filter warranted a change to the baseline. Independent reviewers still need to label exercise types, identities and complete repetitions before evaluating precision, recall, F1 and count error.

## Dataset checks

No video IDs overlapped across the source splits. Participant identity across those video splits remains unknown. The separate angle dataset had no participant, source or angle-hash conflicts across the recorded splits. A sampled similarity check flagged none of the 253 pairs among the 23 development videos. This check cannot rule out all shared frames or edits. Keep these clips in development.

## Live performance, preliminary

The fixed C09 replay completed all four runs. Four OpenCV threads reduced mean backend CPU time per response by about 70% compared with 12 threads. Detection and pose counts matched on the replay. Mean run p95 response latency increased from 83.9 to 98.6 ms.

The webcam test used the MediaPipe application backend at 640 × 480. Five of six runs completed. The last baseline repeat is pending.

| OpenCV threads | Camera setting | Completed runs | Processed FPS | Mean run p95 | CPU ms per response | Peak sampled RSS |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 12 | 10 Hz | 1 | 8.88 | 114.1 ms | 550.9 | 249.5 MiB |
| 4 | 10 Hz | 2 | 10.00 | 93.8 ms | 155.3 | 252.6 MiB |
| 4 | 30 Hz | 2 | 11.32 | 85.4 ms | 148.8 | 250.9 MiB |

FPS is total measured responses divided by measured time. Camera latency covers browser capture through response receipt. CPU time and sampled memory cover the backend process. Six warm-up responses per run were excluded. Across 775 measured responses, 158 contained no pose and none reported multiple poses. No measured response gaps exceeded 500 ms.

The fastest setting remained below the proposed 15 FPS target. Repeat the complete camera sequence under comparable conditions, then test longer sessions and multiple people. Keep the current application settings until these checks and independent validation are complete.
