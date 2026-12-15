# SCARB AI — Development Checkpoint

## Checkpoint Date
December 16, 2026

## Project Objective
AI-based body movement and repetitive movement observation
system aligned with the original medical problem statement.

## Completed Development

- MediaPipe ONNX person detection and pose estimation.
- Browser-compatible H.264 annotated video generation.
- Shared rule-based posture estimation engine.
- Left, right and both-hand raise classification.
- Image-space arm direction estimation.
- Live monitoring posture integration.
- Recorded-video posture analysis.
- Automatic posture timeline CSV generation.
- FastAPI posture timeline endpoint.
- React posture timeline component.
- Posture classification filtering.
- Video timestamp seeking implementation.
- Posture timeline CSV export.
- Dark dashboard styling.

## Verified Test Results

- Backend end-to-end integration: PASSED
- Frontend production build: PASSED
- Annotated video browser playback: PASSED
- Processed frames: 300
- Landmark records: 9900
- Processing speed: 25.05 FPS
- Average inference time: 36.4 ms
- Posture intervals: 93
- Video codec: H.264
- Unknown posture frames: 62%
- Video HTTP range request: PASSED

## Known Limitations

- Current pipeline selects only one detected person.
- Persistent person identity tracking is unavailable.
- Multi-person pose estimation is not implemented.
- Head circle or ellipse visualization is unavailable.
- Posture observations require accuracy validation.
- Temporal smoothing is not implemented.
- Walking classification is not implemented.
- Repetitive movement detection is not integrated.
- Timeline filtering and seeking require browser verification.
- Positive real-camera hand raise testing remains pending.
- Video job registry is currently stored in memory.
- Clinical validation has not been performed.

## Next Development Session

1. Re-examine the original medical problem statement PDF.
2. Map every PDF requirement to current implementation.
3. Inspect person detector and pose pipeline architecture.
4. Design multi-person pose estimation.
5. Introduce persistent person tracking IDs.
6. Implement head-region circle or ellipse visualization.
7. Introduce independent per-person posture observations.
8. Improve temporal stability and observability.
9. Integrate walking and repetitive movement observations.
10. Complete Movement Timeline, Event Review,
    Observability and Session Reports.

## Engineering Constraints

- Preserve existing working architecture.
- Maintain compatibility with live and recorded video.
- Retain raw observations for auditing.
- Do not classify unknown observations as absence of movement.
- Do not commit private recordings, databases or credentials.
- Prioritize original PDF requirements.
- Validate each implementation before proceeding.

## Target Hardware

- Development: Current laptop using WSL Ubuntu.
- Deployment target: Raspberry Pi 5, 8 GB RAM.
- Hardware-specific performance validation remains pending.

## Next Starting Point

Inspect src/vision/pose_pipeline.py and the person detection
module before modifying the existing inference pipeline.