# Movement monitoring • engineering evaluation

The application uses MediaPipe ONNX and spatial tracking. Experimental results below come from separate development runs. Human review is required. A track ID is local to a session and does not establish a person's identity.

| Supervisor request | Evidence | Remaining validation |
|---|---|---|
| Dataset quality | 9,500 decoded frames in 8 readable local files. The audit flagged 72 repeated frames and two potentially related source pairs. Split checks cover shared people, recordings and exact duplicates. | Verify provenance, labels, viewpoints, lighting, occlusion and participant coverage. Establish independent participants for final testing. |
| Pose accuracy | On 48 pilot images, 37 of 111 labelled people matched at IoU 0.30. Visible PCK was 32.00% across all references. Matched OKS was 0.6288. Observable mean error was 17.56 px. | Check detection misses, hip and ankle errors and difficult views on a held-out cohort. |
| Alternative models | With labelled crops supplied, visible PCK was 69.02% for ONNX, 70.46% for Full, 75.38% for Heavy and 97.71% for RTMPose-M. | Evaluate end-to-end throughput and accuracy together before changing models. Crops remove the person detection task. |
| Tracking | ByteTrack reduced ID changes from 10 to 7 on TUD-Campus and 21 to 15 on TUD-Stadtmitte. Misses increased from 95 to 108 and 265 to 287. Mixed IDs remained. | Test crossings, re-entry and occlusion with labelled identities. An idealized crossing test cannot establish real-world identity consistency. |
| Repetitions | In 106 development runs the 145° squat trial matched 186 of 191 with 0 extra, 5 missed and 0.0472 mean absolute count error per run. External non-squat recordings also triggered detections. | Validate independently labelled complete, paused, incomplete and unrelated movements. See the [front raise study](ML-progress-71.md). |
| Live performance | One browser session measured 634 paired frames, 7.14 FPS, pipeline p95 89.4 ms and 9 gaps above 500 ms. A separate unpaced 12-thread replay measured 19.30 pairs/s, process CPU 792.7% on a one-core scale and sampled peak RSS 560.3 MiB. | Measure sustained multi-person browser performance, resource use and disconnect recovery. Movement sessions currently have a 90-second limit. |

## Reliability checks

From the repository root, activate the project environment and run the following commands.

```bash
python -B -m unittest discover -s tests
(cd frontend && npm run build && node --experimental-strip-types --test tests/*.test.mjs)
python -B scripts/check_live_integration.py --models
```

The offline WebSocket check uses temporary storage, synthetic JPEGs, the application router and frontend timing code. It checks message order, timing fields, report delivery and session closure. It does not measure webcam FPS or verify pose quality. Duplicate track assignments are rejected before recording any portion of the frame. The movement stream retains its processed frame count on disconnect.

[Evaluation protocol](ML-evaluation.md) · [Acceptance record](PS2-acceptance.md) · [Runtime checkpoint](ML-progress-67.md)
