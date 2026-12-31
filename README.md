# SAACHIVYA MEDICAL

**Body movement and repetitive movement observation · Problem Statement 2**

Review repeated movements from a laptop camera or a saved video. The application overlays estimated joints, highlights candidate intervals and lets a reviewer return to the evidence. It records what was visible and where the signal was lost. It does not infer intent, cause or diagnosis.

[Run locally](#run-locally) · [Webcam](#live-camera) · [Video upload](#saved-video) · [Review](#review-and-export) · [Tests](#verify-the-installation) · [Evaluation results](docs/evaluation-summary.md) · [Pose and front-raise benchmarks](docs/benchmark-checkpoint.md)

## Run locally

Use a private laptop account. The web interface, inference and storage run on the same machine. Install dependencies once with internet access. Core analysis then runs offline. The two MediaPipe ONNX models are included in [models](models/).

### 1. Prepare the laptop

The commands below work in Ubuntu or an Ubuntu terminal in WSL. Use Python 3.12, Node.js 24 with npm, Git and FFmpeg with `ffprobe` and `libx264`. On other systems, install equivalent tools and use the activation command for your shell.

```bash
sudo apt update
sudo apt install -y git python3-venv ffmpeg
python3 --version
node --version
npm --version
```

If Node.js is missing, install [Node.js 24](https://nodejs.org/en/download) in the environment where you will run npm. For WSL, use Linux Node.js and Python, then open the app in the Windows browser.

### 2. Get the code and build

For a new copy, run the following commands. For an existing checkout, open its root folder and run `git pull --ff-only origin main` instead. Preserve any local edits first.

```bash
git clone https://github.com/sainathgoud1229/Homex-b.git
cd Homex-b
```

From the project root, create the environment once. Skip the first line if you already have a working `.venv`.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
(cd frontend && npm ci && npm run build)
```

### 3. Start the app

```bash
source .venv/bin/activate
python -m scripts.run_local
```

Open **[http://127.0.0.1:8000](http://127.0.0.1:8000)** in Chrome or Edge. Keep the terminal open. The launcher checks the build, models and video tools before starting the interface and API on one port. Stop with **Ctrl+C** after saving your work. Repeat step 3 for subsequent sessions. Rebuild after updating frontend code.

<details>
<summary>Development mode with automatic frontend refresh</summary>

Stop the single-server launcher first. Run each block from the repository root in a separate terminal.

```bash
source .venv/bin/activate
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

```bash
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). In this mode port 8000 serves only the API. [Health](http://127.0.0.1:8000/health) checks server reachability. Run the model check below to verify inference.

</details>

## Live camera

1. Open **Live Monitoring**. Confirm consent and select a camera if several are available. Use a stable view with the relevant joints in frame.
2. Enter an optional **Shared session ID** such as `PS2-001`. Select **Start monitoring** and allow camera access in the browser.
3. Check that the preview shows a skeleton on the intended person. Counts during capture are provisional. If tracking breaks, check lighting, framing and overlap.
4. Select **Stop** and wait for **Report received**. Choose **Review track**, inspect **Replay** and use **Download timing JSON** to save performance measurements.

Live replay is held in the current tab for up to 90 seconds of capture or 64 MiB of annotated frames. Review before navigating away, refreshing or starting another session. Session records can remain after replay is gone. Live timestamps use server receipt time.

## Saved video

1. Open **Video Analysis** and select a decodable MP4, MOV, AVI, MKV or WebM file up to 500 MiB. Start with a short, constant-frame-rate MP4.
2. Select **Multi-person tracking + movement review** even for a single participant if you need repeated-movement events. **Single detection · posture only** provides the simpler posture workflow.
3. Enter the shared code if needed, confirm consent for this file and select **Start AI analysis**. Leave the server running through processing and encoding.
4. On completion, choose a track and check the annotated video. Select **Review evidence** on a candidate to seek to its start. Reopen saved uploads from **Session history → Open recording**.

The tracked workflow checks timestamps against the source. If the source clock cannot be verified, movement results are withheld. Keep the original recording for comparison.

## Review and export

| Question | Where to look |
| --- | --- |
| When was movement visible? | **Movement Timeline** shows intervals by region. **Observability** shows support and gaps. |
| Which events need review? | **Event Review** lets you filter candidates. Inspect the video, correct, dismiss or annotate the observation, then select **Save decisions**. |
| How do I share a review locally? | **Export all tracks + notes** keeps original machine output separate from human decisions. A filtered CSV covers the selected events. |
| How do I reopen a report? | Choose a completed run in **Session Reports**. Use **Export report JSON** or **Export tracks CSV** where available. |

Use the same non-identifying code for related recordings. Each run keeps a distinct ID and a separate clock starting at zero. A shared code does not synchronise videos. Check participant identity visually, especially after disappearance or crossing.

- **Zero** means no candidate was found during supported observations. A dash or null means there was insufficient support. Grey intervals can include missing or very short observations.
- **Events per minute** uses analysable seconds for the selected track. Overlapping regional events count separately, but their shared time counts once in occupied duration.
- **Confidence** describes signal quality. Verify all candidates against the video, including low-confidence results. Experimental slow elbow suggestions remain separate from standard counts.

## Verify the installation

Run these checks from the project root with the Python environment active.

```bash
python -B -m unittest discover -s tests
python -B scripts/check_live_integration.py --models
(cd frontend && npm run lint && npm run build && node --experimental-strip-types --test tests/*.test.mjs)
```

The integration check sends JPEGs through the WebSocket with a fixture and the local ONNX models. Test the physical camera separately. Follow the [local verification checklist](docs/local-validation.md) for a demonstration and the [evaluation protocol](docs/ML-evaluation.md) for accuracy studies.

| Symptom | Action |
| --- | --- |
| Connection refused or wrong page | Check the terminal and [health endpoint](http://127.0.0.1:8000/health). Use port 8000 for the launcher or 5173 for Vite. Stop an older server before switching modes. |
| Camera missing or permission denied | Use a full browser on loopback. Allow camera access in browser and OS settings, close other camera apps and reload. |
| Upload status interrupted | The app retries automatically. Select **Retry status** before uploading again. Check the server terminal and disk space. |
| No usable movement result | Check the mode, track, visibility, continuous tracking time and source clock. A skeleton on one frame does not establish a full repetition. |

## Project structure

| Path | Responsibility |
| --- | --- |
| [frontend/src](frontend/src/) | React and TypeScript workspace, browser capture, timelines, review and exports |
| [backend/app](backend/app/) | FastAPI upload jobs, live WebSocket, SQLite session history and reviewer decisions |
| [src/vision](src/vision/) | OpenCV DNN inference and multi-person pose processing |
| [src/analytics](src/analytics/) and [src/events](src/events/) | Trajectories, posture, observation quality, timestamps and repeated movement |
| [scripts](scripts/) and [tests](tests/) | Local runner, evaluation utilities and regression tests |

## Data handling and scope

Use authorised footage only. Obtain informed parent or guardian consent before recording or processing a child. Use anonymous session codes and avoid identifiable filenames or notes. Agree on retention and deletion before capture.

The prototype has no network user authentication. Keep it on loopback and restrict access to the local account. Uploaded copies, outputs and session records use `backend/uploads/`, `backend/results/` and `backend/sessions.sqlite3`. Use **Delete run** where available. Check remaining files and separately remove any exports, source copies and backups according to the approved policy. Keep these files out of Git.

The PS2 brief specifies an offline laptop application. Public hosting, Raspberry Pi deployment and robot control are outside this release. The current baseline remains MediaPipe ONNX. Alternative models and trackers are [development comparisons](docs/evaluation-summary.md). Independent accuracy testing and qualified specialist validation are still required before any care use.
