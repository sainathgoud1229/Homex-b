# SAACHIVYA MEDICAL | PS2 acceptance record

Baseline [13fbe1a](https://github.com/sainathgoud1229/Homex-b/tree/13fbe1aa869bab51a9a27da59effa210d1ace224). Scope follows the original four-page Body Movement & Repetitive Movement Observation brief. This is a prototype review, not a clinical evaluation. Keep footage and identifiable notes outside Git.

## What is evidenced and what is open

| Brief | Evidence | Remaining check |
| --- | --- | --- |
| §3.1–2, §8 input and tracking | Live and saved skeleton overlays demonstrated. Per-track landmarks and trajectories implemented. | Confirm the intended participant through exits, re-entry and crossings. Tracker IDs can fragment. |
| §3.3–4 repetition and event boundaries | Frequency and cycle checks exist. Baseline synthetic 24 fps wrist motion at 1.5 Hz for 4 s, rest for 2 s, repeat for 4 s gave no event. With 1 s rest it gave one. | Step 50.3 separates these examples. Check real pauses, camera motion, irregular movement and false splits. |
| §3.5, §5 summaries | Region counts, overlap-adjusted occupied time, rates per analysable minute and temporal distribution on the timeline. | Hand-check overlapping events and per-track denominators against an annotated video. |
| §3.6, §4 visibility | Missing support breaks trajectories. Scene checks flag dim, low-detail, flat, near-black and no-person frames. | Low detail is a proxy. Distinguish known occlusion from out-of-frame and unknown loss. Verify partial views, jitter, dim light, blur and person exit. Do not invent a cause for a gap. |
| §3.7, §6–7 records | Standard events include session and event IDs, region, neutral description, times, duration, frequency, confidence and visibility. | Inspect exported JSON for both inputs. Check shared ID, distinct run IDs, HH:MM:SS.mmm, units and unique event IDs. No diagnosis, cause, single score or behavioural label. |
| §5, §8 evidence | Live marker code, upload seeking, live in-memory replay and review UI exist. A saved 489-frame run was restored in a fresh process in an earlier test. | For every positive event, compare both boundaries to source and open replay. Check the live marker during capture. Live time uses server receipt, not a verified camera clock. Review before navigating away. |
| §9 shared rules | Shared code, separate recording clocks, independent analysis and separate reviewer decisions implemented. | Save, reload, correct, dismiss and annotate. Compare original machine data. Check a common test recording with the other modules. Same ID alone does not synchronise clocks. |
| §10 execution | Laptop operation demonstrated. | Disconnect internet after setup and repeat both workflows, including evidence and exports. |
| §12 safeguards | Permission controls, local access guidance and scoped deletion documented. | Confirm access restrictions and approved retention. Verify deletion including local copies, exports and notes with throwaway data. Guardian consent before any child footage. Qualified protocol and validation before care use. |

## Step 50.3 implementation limits

Within each continuous smoothed landmark run, the detector looks for at least four samples spanning at least 0.75 seconds within a narrow band on both axes (10% of minimum cycle amplitude). It also examines movement on either side and rejects candidates spanning the entire rest. Original continuous windows remain available for coverage. This is an experimental engineering choice. It may miss noisy rests or split movements with sustained holds. No cycle, amplitude or frequency threshold was lowered. Reprocess a new run for comparison. Existing saved reports remain unchanged.

## Final demonstration and validation sheet

Use an authorised adult, a stable laptop camera and a non-identifying shared code. Record independent reference times before viewing predictions. Example 30-second sequence, not a mandated length or ground truth: 0–5 still, 5–11 repeated wrist movement, 11–13 still, 13–19 repeat, 19–24 hide wrist, 24–27 leave frame, 27–30 return. Repeat in live and saved modes. Include separate stationary, single lift, simultaneous arms, torso, poor lighting, blur and crossing controls. Use independent recordings for evaluation after tuning.

Record each run below in a private copy. Leave unknown measurements blank.

| Run / input / version | Region / track | Reference start–end | Predicted start–end / ID | Visibility / confidence | Replay / note | Outcome |
| --- | --- | --- | --- | --- | --- | --- |
| | | | | | | |

Agree on region, participant and time overlap criteria with the reviewer before scoring. Match one-to-one. Report matched, missed and extra events, split/merged cases, precision, recall, absolute start/end errors and coverage per input. Use unavailable when a denominator is zero. Report experimental suggestions separately. Check occupied seconds as the union of standard event intervals, rate as 60 × standard count / analysable seconds, and unavailable time as recording length minus analysable time. Never infer accuracy from passing tests. The brief sets no numerical accuracy threshold.

Record laptop, OS, model versions, commit, reviewer, offline result, data removal outcome and unresolved limitations. See PS2-validation.md for setup and detailed checks.
