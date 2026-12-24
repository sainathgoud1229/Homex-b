# SAACHIVYA MEDICAL • 56.3

Run in the project root using the 53.1 WSL interpreter and the original 52.2 data folder. Replace both XXXXXX suffixes with your local run IDs. The private pilot data, checksums and model weights are external prerequisites even with --skip-pilot. Keep probe.py and index.html together.

    outputs/ml_audit/model531-XXXXXX/venv/bin/python -Bu scripts/benchmarks/camera/probe.py outputs/ml_audit/coco-XXXXXX --skip-pilot

Open http://127.0.0.1:8767 in a single Chrome tab. Save each JSON before starting another test.

1. Check delay without camera. Four warm-ups and 40 timed requests send the same 64 KiB dummy payload with a 60 ms simulated workload. Split sends HTTP headers and body separately. Joined sends both in one socket write. The reported extra time subtracts server read and wait time from browser roundtrip time. Browser scheduling and local networking are included. This is a test of the probe only.
2. The default camera comparison repeats 56.2 with the original split responses, switching only runtime configuration (OpenCV, ORT, ORT, OpenCV). Each block has a separate tracker. Keep everyone in view consenting, select the scene, keep the tab visible and repeat the same movements in each block. The camera stops if you hide the tab. Wait for completed before downloading. Early exits include a stop reason if the page remains available.
3. Optional separate camera comparison uses OpenCV only, alternating split, joined, joined, split. Use this to confirm any transport gains under real inference. Keep the same camera setup. No video is saved. Stop the server with Ctrl+C.

The two runtime configurations coexist. Peak RSS covers the process lifetime, CPU is relative to one core and frame rates count successful responses. A missing pose is not a request error. Separate camera blocks do not contain identical frames. No accuracy or deployment claims follow from this test.

## Solo webcam observations

Two completed 120-second OpenCV runs at 960 × 540 used four 30-second blocks each. FPS is successful responses divided by elapsed seconds for each method. Availability is the share of processed frames with at least one returned pose.

| Run | Split FPS | Joined FPS | Split availability | Joined availability |
| --- | ---: | ---: | ---: | ---: |
| 1 | 6.86 | 13.09 | 82.57% | 83.46% |
| 2 | 7.12 | 14.02 | 73.83% | 61.05% |

The separate camera-free test measured median overhead of 46.94 ms with split writes and 4.37 ms with joined writes across 20 timed requests per method. The live blocks used different frames and CPU usage increased with joined writes. Run 2 returned multiple poses in 29 joined frames during a solo session. Investigate these detections and the lower coverage before drawing accuracy conclusions.

This HTTP probe is separate from the application's WebSocket path. Five-minute stability, multi-person identity consistency and application throughput remain open.
