# SAACHIVYA MEDICAL - Development Checkpoint

## Project Objective

SAACHIVYA MEDICAL is a local, offline computer vision observation
application for recording and reviewing body movement and
candidate repetitive movement events.

The project follows Saachivya Medical Problem Statement 2:
Body Movement and Repetitive Movement Observation.

The application provides neutral observations and does not
perform diagnosis or infer clinical meaning.

## Deployment Scope

- Local laptop execution.
- Offline model inference.
- Live laptop-camera monitoring.
- Recorded-video analysis.
- FastAPI backend.
- React and TypeScript frontend.
- SQLite session storage.
- No cloud processing.
- No external hardware deployment requirement.

## Development Checkpoint

December 16, 2026.

Previous published checkpoint: 5682222.

## Completed Vision Development

- MediaPipe ONNX person detection and pose estimation.
- Corrected non-maximum suppression.
- Multi-person pose estimation pipeline.
- Persistent session-local person tracking IDs.
- Pose-quality geometry validation.
- Head-region ellipse estimation.
- Explicit target-person selection.
- Automatic target switching prevented.
- H.264 browser-compatible annotated video generation.

## Completed Movement Analytics

- Individual body landmark trajectories.
- Observation-aware trajectory segmentation.
- Missing observation handling.
- Pixel displacement and velocity calculation.
- Shoulder-relative coordinate normalization.
- Body-relative movement features.
- Fixed temporal median smoothing.
- Optional adaptive temporal smoothing.
- Spectral frequency estimation.
- Peak and trough detection.
- Cycle regularity and recurrence analysis.
- Repetitive movement candidate generation.
- Deterministic candidate identifiers.
- Independent synthetic test reporting.

## Previously Integrated Application Features

- Recorded-video upload and processing.
- Live camera WebSocket endpoint.
- Hand-raise and arm-direction estimation.
- Posture timeline CSV generation.
- React posture timeline component.
- Timestamp seeking implementation.
- Annotated video playback.
- SQLite session management.
- Dark dashboard interface.

## Verified Multi-Person Walking Video Benchmark

- Processed frames: 300.
- Detection observations: 423.
- Successful pose estimates: 336.
- Pose availability: 79.43 percent.
- Tracking IDs created: 12.
- Confirmed tracking IDs: 11.
- Exported landmark records: 11088.
- Processing throughput: 14.78 FPS.
- Duplicate track IDs within frames: zero.

## Verified Real Arm Movement Benchmark

- Source duration: approximately 60.36 seconds.
- Source frames decoded: 3618.
- Sampled analysis frames: 1809.
- Detection observations: 1902.
- Successful pose estimates: 1730.
- Pose availability: 90.96 percent.
- Tracking IDs created: 18.
- Confirmed tracking IDs: 15.
- Body landmark records: 38060.
- Retained landmark records: 24702.
- Trajectory segments: 4043.
- Processing throughput: 8.06 FPS.
- Frequency-eligible wrist runs: 2.
- Repetitive movement candidates: 0.
- Facial landmark coordinates excluded from the new report.

Zero supported candidates does not establish absence of
repetitive movement.

## Adaptive Smoothing Experiment

- Previous smoothed coordinates: 14860.
- Adaptive smoothed coordinates: 18218.
- Additional coordinate records: 3358.
- Additional movement samples: 2572.
- Existing five-sample results preserved.
- No missing observations fabricated.
- Production smoothing default unchanged.
- No increase in detected repetitive movement candidates.

## Target Selection Validation

- Engineering test target: Track 15.
- Total analysed frames: 1809.
- Target observed frames: 333.
- Eligible target pose observations: 307.
- Target body landmark records: 7326.
- Automatic target switching disabled.
- Underlying person identity not visually verified.

## Synthetic Validation

- Pose-quality validation: 6/6 passed.
- Head-region estimation: 6/6 passed.
- Persistent person tracking: 10/10 passed.
- Integrated controlled movement validation: 5/5 passed.
- Frequency estimation: 10/10 passed.
- Repetitive movement candidate validation: 7/7 passed.

These results are development tests, not clinical accuracy
measurements or evidence of real-world detection accuracy.

## Known Limitations

- Tracking identities may fragment or switch incorrectly.
- Real-world repetitive movement accuracy is not established.
- Only two wrist runs were frequency-eligible in the
  real arm movement benchmark.
- Centered smoothing requires future observations.
- Live repetition analysis requires buffering or causal processing.
- Multi-person modules are not yet integrated into the backend.
- Existing live and recorded-video exports require facial
  landmark privacy corrections.
- Target-person selection requires frontend integration.
- Walking recognition and front-facing posture are pending.
- Several dashboard pages remain placeholders.
- Video job persistence requires improvement.
- New development tests require consolidation into an
  automated regression test suite.
- Dependency versions require reproducible environment validation.
- Clinical validation has not been performed.

## Remaining Development Priorities

1. Controlled laptop-camera movement validation.
2. Tracking continuity and association improvement.
3. Privacy-safe skeleton overlays and body landmark exports.
4. Independent posture, hand movement and walking observations.
5. Neutral event descriptions and standardized timestamps.
6. Target-specific observability timeline.
7. Timestamped video evidence and review clips.
8. Session summaries using analysable time.
9. Therapist correction, dismissal and annotation.
10. Multi-person FastAPI integration.
11. Live laptop-camera integration.
12. Complete SAACHIVYA MEDICAL frontend functionality.
13. Approved dark user interface implementation.
14. Consent, access, retention and deletion controls.
15. Automated regression testing.
16. Offline laptop acceptance testing.
17. Real-world accuracy and performance evaluation.
18. Final documentation and release.

## Engineering Constraints

- Preserve raw observations separately from derived features.
- Never interpolate hidden observations into genuine movement.
- Never interpret unavailable tracking as absence of movement.
- Never merge tracking identities without supporting evidence.
- Use neutral descriptions of observable movement.
- Keep machine-generated observations separate from reviewer notes.
- Do not publish private recordings or sensitive observation data.
- Do not claim clinical accuracy without qualified validation.
- Follow the original problem statement acceptance criteria.
