# Saachivya Medical — Body Movement & Repetitive Movement Observation

**Computer Vision | Human Pose Estimation | Temporal Movement Analysis | Local Observation Tool**

A laptop-first computer vision prototype for observing body movement, identifying candidate repeated movement patterns, and generating timestamped, neutral observation records.

> **Project Status:** Initial research, pose-model testing, and 11 keypoint and temporal-analysis experiments completed. Integrated application development and real-world video
 evaluation are in progress.

---

## 1. Project Overview

The objective of this project is to develop a local computer-vision observation tool that analyses visible body movement over time.

The system is designed to:

- Detect a person and estimate visible body keypoints.
- Track keypoint positions across consecutive video frames.
- Analyse movement trajectories and temporal patterns.
- Identify candidate repeated movement events.
- Record event timestamps, duration, frequency, and evidence quality.
- Distinguish observable movement from periods when tracking is unavailable.
- Generate structured session summaries and timestamped review evidence.

The application is intended to support structured observation and professional review. It does not determine the cause or clinical meaning of a movement.

## 2. Problem Statement

**Problem Statement 2 — Body Movement & Repetitive Movement Observation**

Develop a pose-tracking tool that identifies candidate repeated movement events and records their occurrence over time.

The project requirements include:

- Live laptop-camera input.
- Saved-video input.
- Body pose and keypoint tracking.
- Candidate repetitive movement detection.
- Event timestamps and duration.
- Confidence and observability reporting.
- Session summaries and movement timeline.
- Timestamped video evidence.
- Professional review and annotations.
- Local/offline operation.

## 3. System Architecture

The intended processing pipeline is:

```mermaid
flowchart TD
    A["Video Input<br/>Saved Video / Laptop Camera"] --> B["Video Ingestion"]
    B --> C["Person Detection"]
    C --> D["Pose Estimation"]
    D --> E["Keypoint Extraction"]
    E --> F["Keypoint Validation"]
    F --> G["Temporal Tracking"]
    G --> H["Movement Signal Analysis"]
    H --> I["Repeated Movement Detection"]
    I --> J["Event Boundary Estimation"]
    J --> K["Confidence and Observability"]
    K --> L["Session Summary and Timeline"]
    L --> M["Evidence and Review Interface"]
```

**Architecture status:** Initial pose-estimation and temporal-analysis components have been experimentally validated in notebooks. The complete integrated pipeline and user interface are still under development.

## 4. Technology Stack

| Area | Technology |
| --- | --- |
| Programming language | Python 3.12 |
| Computer vision | OpenCV |
| Pose estimation | MediaPipe Pose ONNX through OpenCV DNN |
| Person detection | MediaPipe Person Detection ONNX through OpenCV DNN |
| Numerical processing | NumPy |
| Data analysis | Pandas |
| Visualisation | Matplotlib |
| Experiment environment | Jupyter Notebook |
| Planned browser interface | Streamlit |
| Version control | Git and GitHub |
| Model experimentation | Google Colab and Kaggle Notebooks |
| Pretrained model resources | OpenCV Zoo and Hugging Face |

## 5. Repository Structure

```text
homfx/
│
├── README.md
├── requirements.txt
├── .gitignore
│
├── config/
│   ├── settings.yaml
│   └── model_config.yaml
│
├── notebooks/
│   ├── 01_dataset_research.ipynb
│   ├── 02_dataset_exploration.ipynb
│   ├── 03_pose_model_testing.ipynb
│   ├── 04_keypoint_analysis.ipynb
│   ├── 05_repetition_detection.ipynb
│   └── 06_model_evaluation.ipynb
│
├── data/
│   ├── raw/
│   ├── processed/
│   ├── annotations/
│   └── samples/
│
├── models/
│
├── src/
│   ├── input/
│   ├── vision/
│   ├── tracking/
│   ├── analysis/
│   ├── observability/
│   ├── events/
│   ├── analytics/
│   ├── storage/
│   ├── evidence/
│   └── review/
│
├── app/
│   ├── app.py
│   ├── components/
│   └── pages/
│
├── tests/
│
├── outputs/
│   ├── events/
│   ├── clips/
│   └── reports/
│
└── docs/
    ├── research/
    ├── architecture/
    ├── diagrams/
    └── screenshots/
```

*Note: This is the intended project structure. Some directories and notebooks are planned and have not yet been populated.*

## 6. Development Progress

### Completed Work

| Module | Work Completed | Status |
| --- | --- | --- |
| Notebook 01 | Dataset research and comparison | Completed |
| Notebook 02 | Video ingestion, quality analysis, timestamp validation, and invalid-input testing | Completed |
| Notebook 03 | Pretrained person detection and pose estimation using ONNX models | Completed |
| Notebook 04 | Keypoint geometry, body-region analysis, temporal observability, and repeated-movement experiments | Completed |
| Pose model integration | OpenCV DNN wrappers and model loading | Experimentally validated |
| Real-image inference | Person detection and 33 standard pose landmarks | Validated on one sample image |

### Notebook 04 — Eleven Experiments

1. Body-region keypoint quality analysis.
2. Coordinate normalization and skeleton geometry.
3. Body-relative keypoint representation.
4. Temporal keypoint stability and jitter analysis.
5. Observability gap detection and interval analysis.
6. Body-region observability analysis.
7. Body-region motion analysis.
8. Motion signal and temporal pattern analysis.
9. Repeated movement candidate detection.
10. Movement event boundary refinement.
11. Movement event confidence estimation.

### Experimental Results

A controlled synthetic temporal sequence was generated with:

- Duration: 6 seconds.
- Sampling rate: 30 FPS.
- Total frames: 180.
- Standard pose landmarks: 33.
- Simulated right-wrist movement: 1.5 cycles per second.
- Simulated left-wrist unavailability: 0.5 seconds.

The repetition analysis recovered a peak-based frequency of **1.5 Hz**.

The event-boundary experiment estimated the simulated movement interval with approximately one-frame boundary error at 30 FPS.

The experimental confidence calculation produced a heuristic evidence score of **95.76/100** for the controlled synthetic example.

**Important:** These are synthetic algorithm-validation results. They are not clinical measurements, real-world accuracy claims, or validated confidence probabilities.

## 7. Pose Estimation Models

The prototype uses two pretrained ONNX models from OpenCV Zoo.

| Model | Purpose |
| --- | --- |
| MediaPipe Person Detection | Detects a person and estimates detector landmarks |
| MediaPipe Pose Estimation | Estimates 33 standard body pose landmarks |

The models are executed using OpenCV's DNN module.

The current implementation has been tested on a real sample image. This validates model loading and still-image inference, but does not establish reliable temporal tracking under changing lighting, occlusion, camera movement, or body orientation.

Model files are stored in the `models/` directory. Their corresponding licence files are included in `src/vision/`.

## 8. Observability and Event Reporting

The system is designed to distinguish:

- Observable body movement.
- Partially observable body regions.
- Not-observable body regions.
- Person-not-detected intervals.
- Low-confidence or unreliable keypoint estimates.

A candidate event is intended to contain:

| Field | Description |
| --- | --- |
| session_id | Unique observation session identifier |
| event_id | Unique candidate event identifier |
| body_region | Relevant body region |
| movement_description | Neutral description of movement |
| start_timestamp | Estimated event start |
| end_timestamp | Estimated event end |
| duration | Event duration in seconds |
| frequency | Estimated recurrence frequency |
| confidence | Evidence-quality level |
| observability_status | Observable, partial, or not observable |
| evidence_reference | Relevant video or timestamp reference |

The final application should also report analysable duration and tracking-unavailable duration.

## 9. Dataset Research

Candidate datasets investigated:

- RepCount
- KTH
- SSBD
- StimASD
- ASDPose

Dataset suitability, access restrictions, licensing, and annotation compatibility must be verified before using any dataset for model training or evaluation.

No unrestricted dataset usage is assumed.

The initial prototype uses pretrained models and controlled synthetic temporal data for algorithm testing. Dataset-based model training has not yet been completed.

## 10. Model Training and Experimentation Strategy

Model training and experiments may use:

| Platform | Planned Purpose |
| --- | --- |
| Google Colab | GPU-backed model training, fine-tuning, and experiments |
| Kaggle Notebooks | Dataset exploration, model experiments, and GPU-backed training |
| Hugging Face | Pretrained models, model resources, evaluation, and model sharing |
| Local environment | Final model integration and offline inference |

Training or fine-tuning will be considered only when supported by dataset availability, licensing, annotation quality, and evaluation requirements.

Any trained model will be evaluated on a separate test set before integration. Where technically supported, model weights will be exported in ONNX format for local inference through OpenCV.

Sensitive participant videos, especially videos of children, must not be uploaded to external platforms without explicit authorisation and appropriate informed consent.

## 11. Planned Application Features

The intended browser-based application will include:

1. Session dashboard.
2. Saved-video analysis.
3. Live laptop-camera input.
4. Person and pose visualisation.
5. Keypoint tracking.
6. Candidate repeated movement detection.
7. Movement timeline.
8. Tracking observability intervals.
9. Timestamped evidence review.
10. Session summary and CSV export.
11. Professional review and annotation fields.

A local Streamlit interface is planned. Public cloud processing of sensitive participant videos is not part of the intended deployment.

## 12. Evaluation Plan

The next development stages will focus on:

- Repetition detection precision and recall.
- Event start and end timestamp accuracy.
- Frequency estimation error.
- False-positive detection caused by keypoint jitter.
- Observability detection during occlusion.
- Performance under different lighting conditions.
- Performance under different body orientations.
- Saved-video processing reliability.
- Processing speed and memory usage.

Evaluation on controlled synthetic data must be reported separately from evaluation on real human video.

## 13. Privacy, Ethics and Safety

This project is a computer-vision observation aid, not a diagnostic system.

- It does not diagnose autism or any medical condition.
- It does not infer distress, intention, emotion, or the cause of a movement.
- Candidate movement events are neutral observations, not clinical conclusions.
- Hidden or untracked periods must never be interpreted as proof that no movement occurred.
- Human review and correction must remain possible.
- Machine-generated observations and professional annotations must be clearly separated.
- Video of children must only be collected and processed with appropriate informed parent or guardian consent.
- Sensitive recordings must remain local and access-controlled, with an appropriate retention and deletion policy.

The system is intended to support structured observation and professional discussion, not replace qualified clinical assessment.

## 14. Current Limitations

- Temporal movement experiments currently use controlled synthetic keypoint sequences.
- Real-image pose inference has been tested on a limited sample.
- Real human video evaluation is still required.
- The complete person-tracking and repetition-detection pipeline is not yet integrated.
- Live-camera and saved-video application workflows are pending.
- The final event-review interface is pending.
- Model performance across different lighting conditions, occlusions, and camera angles requires further testing.
- Clinical validation has not been performed.

## 15. Getting Started

### Prerequisites

- Python 3.12 recommended for the current development environment.
- Git.
- Jupyter Notebook or JupyterLab.
- OpenCV-compatible ONNX models.
- Required Python packages listed in `requirements.txt` once the dependency manifest is finalised.

### Clone the Repository

```bash
git clone https://github.com/sainathgoud1229/Homex-b.git
cd Homex-b
```

### Create a Virtual Environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Install Dependencies

The dependency manifest is still being finalised against the tested OpenCV environment. Install dependencies after the compatibility-tested `requirements.txt` is committed.

### Open the Notebooks

```bash
jupyter lab
```

Run the notebooks in numerical order.

## 16. Future Development Roadmap

- [x] Dataset research and comparison.
- [x] Video ingestion and validation experiments.
- [x] Pretrained ONNX model loading.
- [x] Real-image person detection and pose inference.
- [x] Keypoint geometry and body-region analysis.
- [x] Synthetic temporal observability analysis.
- [x] Synthetic repeated-movement candidate detection.
- [ ] Notebook 05 — integrated repetition-detection pipeline.
- [ ] Notebook 06 — model and algorithm evaluation.
- [ ] Modular source-code integration.
- [ ] Saved-video application workflow.
- [ ] Live laptop-camera workflow.
- [ ] Event review and evidence interface.
- [ ] End-to-end testing.
- [ ] Local application release and demonstration.

## 17. Project Repository

**GitHub:** <https://github.com/sainathgoud1229/Homex-b>

---

**Saachivya Medical — Problem Statement 2**

*Computer Vision Observation Aid for Body Movement and Repetitive Movement Analysis*

## 18. Real-Video Pose Processing Validation

A complete saved-video pose-processing test was successfully executed using a Pexels exercise video for technical validation.

| Metric | Result |
|---|---:|
| Source video duration | 60.36 seconds |
| Source resolution | 3840 × 2160 |
| Source frame rate | 59.94 FPS |
| Frames processed | 3,618 |
| Landmark records | 119,394 |
| Landmarks per frame | 33 |
| Inference resolution | 1280 × 720 |
| Processing time | 244.67 seconds |
| Processing throughput | 14.79 FPS |

The pipeline generated an annotated video, frame-level summary CSV, and landmark-level CSV.

**Validation boundary:** This experiment validates saved-video ingestion and pose estimation across the complete video. It does not yet validate temporal identity tracking, repetition detection, clinical accuracy, or real-time camera performance. The source exercise video is retained locally and is not included in this repository.
