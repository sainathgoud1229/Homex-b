# SAACHIVYA MEDICAL

[Evaluation results and limitations](docs/evaluation-summary.md) · [Acceptance checks](docs/PS2-acceptance.md)

### AI-Powered Human Movement Monitoring and Video Analysis Platform

**SAACHIVYA MEDICAL** is a computer vision-based movement monitoring platform designed to support the observation and review of human body movements through live camera input and uploaded video recordings.

The application combines a **React frontend**, **FastAPI backend**, and **MediaPipe-based ONNX pose estimation models** to process video frames, visualize detected body landmarks, and organize monitoring sessions.

> **Project status:** Active development  
> **Application type:** Local-first computer vision application  
> **Primary objective:** Human movement observation and review

---

## Table of Contents

1. [Overview](#overview)
2. [Key Features](#key-features)
3. [System Architecture](#system-architecture)
4. [Technology Stack](#technology-stack)
5. [Project Structure](#project-structure)
6. [Prerequisites](#prerequisites)
7. [Installation and Setup](#installation-and-setup)
8. [Running the Application](#running-the-application)
9. [Application Workflow](#application-workflow)
10. [Backend API](#backend-api)
11. [Machine Learning Models](#machine-learning-models)
12. [Testing](#testing)
13. [Privacy and Data Handling](#privacy-and-data-handling)
14. [Current Limitations](#current-limitations)
15. [Roadmap](#roadmap)
16. [Disclaimer](#disclaimer)

---

## 1. Overview

Human movement observation can involve reviewing body posture, visible landmarks, and movement patterns across video recordings.

SAACHIVYA MEDICAL aims to provide a structured software environment for this process.

The platform currently supports two primary workflows:

- **Live Monitoring:** Captures camera frames, processes them through a pose estimation pipeline, and displays annotated visual output.
- **Video Analysis:** Accepts uploaded video recordings and processes them to generate annotated video and structured frame-level data.

The system is designed with a modular architecture so that additional movement analytics, temporal analysis, and review capabilities can be integrated as development progresses.

---

## 2. Key Features

### Live Monitoring

- Camera access through the browser.
- User consent before starting a monitoring session.
- Real-time frame transmission using WebSocket communication.
- Backend-based person detection and pose estimation.
- Visualization of annotated frames and detected body landmarks.
- Session creation and lifecycle management.
- Live pose metadata and observability information.

### Uploaded Video Analysis

- Upload support for MP4, AVI, MOV, MKV, and WEBM files.
- Video processing through the FastAPI backend.
- Background processing with job-status monitoring.
- Annotated video generation.
- Landmark-level CSV output.
- Frame-level summary CSV output.

### Session Management

- SQLite-based local session storage.
- Session creation and status tracking.
- Session listing and review endpoints.
- Session lifecycle handling for live monitoring.

### Application Interface

- React-based frontend.
- Separate Live Monitoring and Video Analysis workflows.
- TypeScript-based application development.
- Responsive interface components.

---

## 3. System Architecture

The application follows a modular client-server architecture.

```mermaid
flowchart TD
    A[User] --> B[React Frontend]

    B --> C[Live Monitoring]
    B --> D[Video Analysis]

    C --> E[WebSocket Connection]
    D --> F[HTTP Upload API]

    E --> G[FastAPI Backend]
    F --> G

    G --> H[Video Processing Service]
    G --> I[Live Pose Pipeline]
    G --> J[Session Repository]

    H --> K[MediaPipe ONNX Models]
    I --> K

    K --> L[Person Detection]
    L --> M[Pose Estimation]

    M --> N[Annotated Frames]
    H --> O[Annotated Video]
    H --> P[Landmark CSV]
    H --> Q[Frame Summary CSV]

    J --> R[(SQLite Database)]
```

### Processing Flow

1. The user selects Live Monitoring or Video Analysis.
2. The frontend captures camera frames or uploads a video.
3. The backend receives the input through WebSocket or HTTP.
4. The relevant processing pipeline performs person detection and pose estimation.
5. Annotated visual output and available metadata are returned or saved.
6. Session information is maintained using the local SQLite database.

---

## 4. Technology Stack

| Component | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Styling | CSS, Tailwind CSS |
| Backend | Python, FastAPI |
| API Communication | REST API, WebSocket |
| Computer Vision | OpenCV |
| Pose Estimation | MediaPipe ONNX models |
| Numerical Processing | NumPy |
| Data Processing | Pandas |
| Database | SQLite |
| Testing | Pytest |
| Version Control | Git, GitHub |

---

## 5. Project Structure

```text
Homex-b/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── live.py
│   │   │   ├── sessions.py
│   │   │   └── video.py
│   │   │
│   │   ├── schemas/
│   │   ├── services/
│   │   │   └── video_service.py
│   │   ├── storage/
│   │   │   └── session_repository.py
│   │   ├── config.py
│   │   └── main.py
│   │
│   └── requirements.txt
│
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   │   ├── LiveMonitoring.tsx
│   │   │   └── VideoAnalysis.tsx
│   │   ├── services/
│   │   │   └── videoApi.ts
│   │   ├── App.tsx
│   │   ├── App.css
│   │   └── index.css
│   ├── package.json
│   └── vite.config.ts
│
├── models/
│   ├── person_detection_mediapipe_2023mar.onnx
│   └── pose_estimation_mediapipe_2023mar.onnx
│
├── src/
│   ├── analysis/
│   ├── analytics/
│   ├── events/
│   ├── evidence/
│   ├── input/
│   ├── observability/
│   ├── review/
│   ├── storage/
│   ├── tracking/
│   └── vision/
│
├── config/
├── data/
│   ├── annotations/
│   ├── processed/
│   ├── raw/
│   └── samples/
│
├── docs/
│   ├── architecture/
│   ├── diagrams/
│   ├── research/
│   └── screenshots/
│
├── notebooks/
├── outputs/
│   ├── clips/
│   ├── events/
│   └── reports/
│
├── tests/
├── .gitignore
└── README.md
```

*Note: Runtime data, model weights, and generated outputs may be excluded from version control. The structure above represents the major project areas.*

---

## 6. Prerequisites

Install the following before running the application:

- Python 3.10 or later (Python 3.12 is recommended).
- Node.js and npm.
- Git.
- A modern browser with camera access.
- The required ONNX model files.

Check your installations:

```powershell
python --version
node --version
npm --version
git --version
```

---

## 7. Installation and Setup

### Step 1: Clone the repository

```powershell
git clone https://github.com/sainathgoud1229/Homex-b.git
cd Homex-b
```

### Step 2: Set up the Python backend

Create a virtual environment:

```powershell
python -m venv .venv
```

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Install backend dependencies:

```powershell
pip install --upgrade pip
pip install -r backend/requirements.txt
```

### Step 3: Configure model files

Place the required ONNX files inside the root `models/` directory:

```text
models/
├── person_detection_mediapipe_2023mar.onnx
└── pose_estimation_mediapipe_2023mar.onnx
```

The model paths are configured in:

```text
backend/app/config.py
```

Model weights are not included in this repository. Obtain them from their authorized source before running inference.

### Step 4: Install frontend dependencies

Open another PowerShell terminal:

```powershell
cd frontend
npm install
```

---

## 8. Running the Application

The frontend and backend run as separate processes.

### Start the backend

From the repository root, with the Python virtual environment activated:

```powershell
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

Backend API:

```text
http://127.0.0.1:8000
```

Interactive API documentation:

```text
http://127.0.0.1:8000/docs
```

### Start the frontend

Open another terminal:

```powershell
cd frontend
npm run dev
```

Open the application:

```text
http://localhost:5173
```

Make sure the backend is running before using live monitoring or video processing.

---

## 9. Application Workflow

### Live Monitoring

1. Open the Live Monitoring page.
2. Provide the required consent.
3. Select an available camera.
4. Start monitoring.
5. The browser captures video frames.
6. Frames are transmitted to the backend through WebSocket.
7. The backend performs person detection and pose estimation.
8. Annotated frames and pose metadata are displayed.
9. Stop monitoring to close the session.

### Video Analysis

1. Open the Video Analysis page.
2. Select a supported video file.
3. Upload the recording.
4. The backend processes the video.
5. Monitor the processing status.
6. Review the generated output files when processing completes.

Generated outputs include:

- Annotated video.
- Landmark CSV.
- Frame summary CSV.

---

## 10. Backend API

The backend exposes REST endpoints and a WebSocket endpoint.

| Interface | Endpoint | Purpose |
|---|---|---|
| Live Monitoring | `/api/v1/live/ws` | Real-time frame processing |
| Video Analysis | `/api/v1/videos` | Video upload and processing workflow |
| Sessions | `/api/v1/sessions` | Session management |

The exact HTTP methods and request schemas are defined in the backend API modules and can be inspected through the interactive API documentation at `/docs`.

### WebSocket Communication

Live Monitoring uses:

```text
ws://127.0.0.1:8000/api/v1/live/ws
```

The frontend sends image frames, and the backend returns pose-processing results and annotated image data.

---

## 11. Machine Learning Models

The current vision pipeline uses ONNX-format MediaPipe models.

| Model | Purpose |
|---|---|
| `person_detection_mediapipe_2023mar.onnx` | Person detection |
| `pose_estimation_mediapipe_2023mar.onnx` | Human pose estimation |

### Vision Pipeline

**Person Detection → Pose Estimation → Landmark Processing → Visualization**

The pipeline uses detected person regions to support pose estimation and produces frame-level landmark information for visualization and analysis.

---

## 12. Testing

Run backend tests from the repository root:

```powershell
pytest -q
```

Build the frontend for production:

```powershell
cd frontend
npm run build
```

The frontend build runs TypeScript checks and generates optimized production assets in `frontend/dist/`.

---

## 13. Privacy and Data Handling

SAACHIVYA MEDICAL is designed around local processing and local data storage during development.

- Camera access requires browser permission.
- Live monitoring includes a consent step.
- Uploaded videos are processed by the local backend.
- Session metadata is stored in SQLite.
- Uploaded videos and generated processing outputs are runtime data and should not be committed to GitHub.
- Users should handle recordings and exported data responsibly.

Before deploying the application for real-world use, additional security, access control, retention, and consent requirements must be implemented and validated.

---

## 14. Current Limitations

This project is under active development.

Current limitations include:

- Pose estimation quality depends on camera placement, lighting, occlusion, and video quality.
- Live processing performance depends on available hardware and input resolution.
- Pose landmarks are not equivalent to clinical measurements.
- Full temporal movement classification and repetition counting are not yet represented as completed production features.
- Therapist review and advanced session analytics require further development.
- The application has not been established as a clinically validated medical device.

---

## 15. Roadmap

Planned development areas include:

- [ ] Temporal movement analysis.
- [ ] Repetition detection and counting.
- [ ] Movement-event segmentation.
- [ ] Session timeline and interval-based review.
- [ ] Exportable session reports.
- [ ] Enhanced observability and quality indicators.
- [ ] More comprehensive automated testing.
- [ ] Improved performance and deployment workflows.
- [ ] Secure user authentication and access control.

---

## 16. Disclaimer

SAACHIVYA MEDICAL is a software development and research project focused on computer vision-based human movement observation.

It is intended to support visualization and review of movement data. It does not diagnose medical conditions, provide treatment recommendations, or replace professional medical assessment.

All outputs should be interpreted by appropriately qualified professionals in the relevant context.

---

## Author and Repository

**GitHub:** [sainathgoud1229](https://github.com/sainathgoud1229)

**Repository:** [SAACHIVYA MEDICAL — Homex-b](https://github.com/sainathgoud1229/Homex-b)

---

*Built with Python, FastAPI, React, TypeScript, OpenCV, and MediaPipe ONNX.*
