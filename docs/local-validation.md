# Local verification and outstanding checks

This checklist covers the laptop prototype in the PS2 brief. It separates a working data path from evidence about movement accuracy. See the [setup guide](../README.md), [acceptance protocol](PS2-acceptance.md) and [supervisor evaluation summary](evaluation-summary.md).

## What the engineering checks established

| PS2 area | Evidence | Still to verify |
| --- | --- | --- |
| Both inputs | Chromium exercised a 32-second tracked MP4, a 5-second posture-only upload and live capture from a virtual camera with local ONNX models. An interrupted status request and a failed JPEG capture were retried. | Repeat with the target laptop's physical camera, offline, after updating. |
| Tracking and visibility | The browser received annotated frames. Tests distinguish visible stillness, unsupported regions, a predicted point outside the image and a low-visibility point inside it. | Inspect overlay alignment, blur, occlusion, exits and crossings by hand. Possible occlusion is a hint. An ID can switch people. |
| Time records | All 320 frames of the tracked upload were reported with a verified source clock. The player sought to 7.25 s. A controlled movement test checked event times and the annotated file clock. | Compare real event starts and returns with independent labels. Live capture uses server receipt time. |
| Summary | A controlled wrist trajectory at 1.5 Hz produced one event. Checks cover event duration, frequency, rates, missing intervals and overlap. | The 32-second real clip provided no continuous analysable support on the selected track. Its count is unavailable. This run cannot establish repetition accuracy. |
| Evidence and decisions | Tests cover byte-range playback, saved corrections, stale revision rejection, unchanged machine output and deletion. The browser reopened the report and exported JSON. With a controlled event, Review evidence sought to 0.166667 s and the filtered CSV included the movement description and corrected decision. | Confirm every candidate against the original recording and assess missed events. Check live evidence before leaving the page. |
| Language and records | The event test checks neutral wording, review status, confidence category, shared ID and HH:MM:SS.mmm. Reviewer entries are separate. | Confirm the shared code and clock convention with both companion modules. |
| Local processing | The built application and API ran together on loopback. The fixture and ONNX socket checks each paired six frames and closed with a report. | Test a disconnected laptop after installation. A working browser test does not establish sustained hardware performance. |

The [workflow tests](../tests/test_local_workflows.py) use temporary storage. The positive control replaces pose inference with known coordinates but uses real upload processing, encoding, timestamp checks, report generation and review storage. The browser test with a virtual camera exercised frame transport, stopping, replay and timing export. The test recordings and private reports are excluded from this repository.

## Laptop demonstration

1. Install and build once, disconnect the network and start the local launcher. Use an authorised adult for a demonstration. Keep the camera still with both wrists, elbows and shoulders visible.
2. Assign an anonymous shared code. Record expected movement times independently of model predictions. Include stillness, repeated movement, a pause, a single incomplete movement, a hidden joint and an exit. Run both input modes. Label each recording against its own clock.
3. Check the overlay and live candidate marker. Stop before the capture limit. Compare the report with the actual visible intervals. Check that gaps do not count as evidence of stillness. Inspect a candidate and a gap by seeking to their starts.
4. Save a correction, dismissal or note. Reopen the saved review. Compare the machine events before and after, check both identifiers and inspect the CSV and JSON. Check that overlapping region durations count once in total occupied time.
5. Repeat with two people crossing, overlapping and leaving. Compare assigned IDs with independent identity labels. Reject mixed tracks from participant-level conclusions. Check dropped responses, lag, CPU and memory alongside FPS.
6. Use disposable test data to confirm local deletion. Check uploads, generated results and exported copies. Keep only what the approved retention policy permits.

## Accuracy and release limits

Keep the current MediaPipe ONNX pipeline fixed as the baseline. Compare one change at a time on the same clips. Separate participants and related recordings across training, validation and held-out testing. Confirm annotation quality, missing landmarks, duplicate frames, camera views, lighting and participant coverage before fine-tuning.

Report joint errors, PCK and OKS for the complete pipeline separately from pre-cropped poses. Include missed people, ID switches, lost tracks and cross-person links. Score complete, partial, paused and unrelated actions with one-to-one reference matching. Report false positives, misses, precision, recall, count error and timing errors. Keep development trials and experimental suggestions separate.

Sustained multi-person camera testing, independent labelled validation and qualified specialist review remain open. The current live review limit is 90 seconds or 64 MiB. Repeated short sessions cannot establish long-session stability. Section 10 excludes public processing and Raspberry Pi deployment from this version.
