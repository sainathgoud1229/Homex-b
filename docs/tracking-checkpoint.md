# Pose, front raises and tracking · Steps 2.5–3.6

**Keep the submitted MediaPipe pipeline and PersonTracker.** The tracker trial improved pooled IDF1 but recovered fewer identities after gaps. The hip threshold trial recovered angles without changing any repetition times.

These offline experiments reuse [development data](benchmark-checkpoint.md). Participant independence remains unverified. The 104 source endpoints and 36 AI draft intervals are different proxies. Neither establishes manually verified front-raise accuracy.

## Front raises on 23 clips

Steps 2.5–2.7 compared one change at a time against the original right-arm rule. Allowing separated tracks increased usable samples from 3,402 to 3,492 but the extra C06 return belonged to another track. Selecting the most frequent confirmed ID removed that event and left 3,363 samples.

| Rule | Usable samples | Outputs | Endpoint matches | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Original | 3,402 | 5 | 2 | 40.00% | 1.92% | 3.67% |
| More visible arm per block | 3,737 | 6 | 2 | 33.33% | 1.92% | 3.64% |

Steps 2.8–2.9 exposed a label problem. Both matches in C14 appeared to be side raises on AI spot review. A possible forward lift in C09 missed the endpoint tolerance. C05 and C07 were control triggers. Requiring parallel arm direction removed every original event and left 30 of 36 draft windows uncertain. Human review is pending.

## Full-image pose and angle availability

Steps 3.0–3.4 kept the MediaPipe detector fixed. On 140 COCO development images, visible PCK counts missing predictions as misses across 3,834 visible joints. The distance tolerance is 10% of the longer reference box side. OKS uses matched poses before the hip confidence filter. Mean hip error uses available visible right hips only.

| Pose model | Visible PCK | Matched OKS | Right hip PCK | Mean hip error |
|---|---:|---:|---:|---:|
| MediaPipe | 31.85% | 0.66180 | 30.29% | 24.74 px |
| RTMPose-M, hip 0.50 | 35.81% | 0.86047 | 33.61% | 8.33 px |
| RTMPose-M, hip 0.40 | 36.07% | 0.86047 | 37.76% | 8.52 px |

On the exercise clips, RTMPose lost 993 usable samples and gained 157 relative to MediaPipe. Low hip confidence affected 890 losses. Lowering only the right hip threshold recovered 534 angles (2,566 to 3,100), including 14 in draft windows. Both settings yielded eight returns, two control triggers and one endpoint match (12.50% precision, 0.96% recall, 1.79% F1 against the proxy).

## Tracking

Step 3.5 tested continuity rules separately. Strict filtering retained 652 correct and 3 cross-person links out of 1,051 correct and 19 cross-person links. Limited filtering retained 1,027 and 10 respectively. The exercise replay gained only three usable samples under limited filtering and no extra returns.

Step 3.6 restored the original gates and changed assignment order alone. ActiveFirst matches recently observed tracks before missing tracks. Both use the same detections, cost, confirmation and expiry rules.

| Metric | PersonTracker | ActiveFirst |
|---|---:|---:|
| TUD-Campus IDF1 | 63.82% | 59.41% |
| TUD-Stadtmitte IDF1 | 62.36% | 65.78% |
| Pooled IDF1 | 62.72% | 64.23% |
| Switches | 31 | 30 |
| Switches during overlap | 25 | 28 |
| Same ID after a gap | 29/47 | 26/47 |
| Correct adjacent links | 1,051 | 1,054 |
| Cross-person links | 19 | 15 |

Both matched 1,155 of 1,515 references with 117 unmatched predictions. Both produced 3,402 usable exercise samples and five identical return times. Exercise identities lack independent labels.

Matching maximizes pair count at IoU ≥ 0.50, then summed IoU. A switch compares with the last matched ID, including across gaps. Overlap means current reference IoU above 0.10 with another reference. Returns follow at least one unmatched frame. Adjacent links require confirmed observations with the same tracker ID and known references entering a multi-detection frame. IDF1 pools globally assigned identity counts from each sequence.

## Reproduce the tracking comparison

From the repository root in the project Python environment, use the cached files or fetch the four public inputs below. The evaluator checks SHA-256 before scoring. The optional exercise trace stays local.

```bash
set -e
export PYTHONPATH="$PWD"
python -B -m unittest discover -s scripts/benchmarks/front_raise
python -B -m unittest discover -s scripts/benchmarks/tracking
D=$(mktemp -d)
for s in TUD-Campus TUD-Stadtmitte; do
  curl -fsSL --retry 3 "https://raw.githubusercontent.com/abewley/sort/master/data/train/$s/det/det.txt" -o "$D/$s.det"
  curl -fsSL --retry 3 "https://raw.githubusercontent.com/cheind/py-motmetrics/develop/motmetrics/data/$s/gt.txt" -o "$D/$s.gt"
done
python -B scripts/benchmarks/tracking/evaluate.py "$D"
```

Append `--exercise /path/to/exercise.json` to replay the saved Step 3.6 trace from the local ZIP. This option reads cached observations without decoding the original clips. The earlier pose and movement figures summarize separate offline runs.

Next isolate identity recovery after gaps. Keep unseen participants and human-labelled repetitions for independent evaluation.
