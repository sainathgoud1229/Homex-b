
from pathlib import Path
from datetime import datetime
import tempfile
import uuid

import cv2
import pandas as pd
import streamlit as st

from src.analytics.video_pose_processor import process_video


# ==================================================
# CONFIGURATION
# ==================================================

ROOT = Path(__file__).resolve().parents[2]

PERSON_MODEL = ROOT / "models/person_detection_mediapipe_2023mar.onnx"
POSE_MODEL = ROOT / "models/pose_estimation_mediapipe_2023mar.onnx"

OUTPUT_CLIPS = ROOT / "outputs/clips"
OUTPUT_REPORTS = ROOT / "outputs/reports"

OUTPUT_CLIPS.mkdir(parents=True, exist_ok=True)
OUTPUT_REPORTS.mkdir(parents=True, exist_ok=True)


# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Video Analysis | SAACHIVYA",
    page_icon="🎥",
    layout="wide",
)

st.title("Video Analysis")
st.caption(
    "Upload a video and perform local human pose estimation "
    "using the existing MediaPipe ONNX pipeline."
)

st.info(
    "This system generates body-pose observations. "
    "Algorithmic movement candidates require human review "
    "and are not medical diagnoses."
)


# ==================================================
# MODEL VALIDATION
# ==================================================

if not PERSON_MODEL.exists() or not POSE_MODEL.exists():
    st.error("Required ONNX models are missing from the models directory.")
    st.stop()


# ==================================================
# VIDEO UPLOAD
# ==================================================

st.subheader("1. Upload Video")

uploaded_video = st.file_uploader(
    "Choose a video file",
    type=["mp4", "avi", "mov", "mkv"],
    help="Select a video stored on your computer.",
)

if uploaded_video is not None:

    file_extension = Path(uploaded_video.name).suffix.lower()

    if file_extension not in [".mp4", ".avi", ".mov", ".mkv"]:
        st.error("Unsupported video format.")
        st.stop()

    st.success(f"Video selected: {uploaded_video.name}")

    st.video(uploaded_video.getvalue())

    # Read metadata from the uploaded video.
    with tempfile.TemporaryDirectory() as temp_dir:

        temp_input = Path(temp_dir) / f"input{file_extension}"
        temp_input.write_bytes(uploaded_video.getvalue())

        capture = cv2.VideoCapture(str(temp_input))

        if not capture.isOpened():
            st.error("Could not read the uploaded video.")
            st.stop()

        fps = capture.get(cv2.CAP_PROP_FPS)
        frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))

        capture.release()

    if fps <= 0 or frame_count <= 0:
        st.error("Invalid video metadata.")
        st.stop()

    duration = frame_count / fps

    st.subheader("2. Video Information")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Resolution", f"{width} × {height}")
    c2.metric("Frame Rate", f"{fps:.2f} FPS")
    c3.metric("Total Frames", f"{frame_count:,}")
    c4.metric("Duration", f"{duration:.2f} sec")

    st.divider()

    # ==================================================
    # PROCESSING OPTIONS
    # ==================================================

    st.subheader("3. Processing Configuration")

    processing_mode = st.radio(
        "Select processing mode",
        [
            "Quick test (first 300 frames)",
            "Full video processing",
        ],
        horizontal=True,
    )

    if processing_mode.startswith("Quick"):
        max_frames = 300
        st.caption(
            "Quick test processes up to the first 300 frames. "
            "This is useful for checking the pipeline."
        )
    else:
        max_frames = None
        st.warning(
            "Full processing may take several minutes depending "
            "on video length and computer performance."
        )

    st.caption("Processing runs locally using your existing ONNX models.")

    # ==================================================
    # PROCESS VIDEO
    # ==================================================

    if st.button(
        "Start Video Analysis",
        type="primary",
        use_container_width=True,
    ):

        session_id = (
            "S-UPLOAD-"
            + datetime.now().strftime("%Y%m%d-%H%M%S")
            + "-"
            + uuid.uuid4().hex[:6].upper()
        )

        output_video = (
            OUTPUT_CLIPS / f"{session_id}_annotated.mp4"
        )

        landmark_csv = (
            OUTPUT_REPORTS / f"{session_id}_landmarks.csv"
        )

        frame_csv = (
            OUTPUT_REPORTS / f"{session_id}_frame_summary.csv"
        )

        try:

            with tempfile.TemporaryDirectory() as temp_dir:

                input_path = Path(temp_dir) / (
                    f"uploaded_video{file_extension}"
                )

                input_path.write_bytes(uploaded_video.getvalue())

                progress = st.progress(0)
                status = st.empty()

                status.info(
                    "Loading ONNX models and initializing video processing..."
                )
                progress.progress(10)

                status.info(
                    "Running person detection and pose estimation..."
                )
                progress.progress(20)

                result = process_video(
                    input_video=input_path,
                    person_model=PERSON_MODEL,
                    pose_model=POSE_MODEL,
                    output_video=output_video,
                    landmark_csv=landmark_csv,
                    frame_summary_csv=frame_csv,
                    session_id=session_id,
                    inference_width=1280,
                    max_frames=max_frames,
                )

                progress.progress(100)
                status.success("Pose processing completed successfully!")

            st.session_state["video_analysis_result"] = {
                "session_id": session_id,
                "output_video": str(output_video),
                "landmark_csv": str(landmark_csv),
                "frame_csv": str(frame_csv),
                "result": result,
            }

        except Exception as error:
            st.error(f"Video processing failed: {error}")

            st.exception(error)


# ==================================================
# DISPLAY PROCESSING RESULTS
# ==================================================

analysis = st.session_state.get("video_analysis_result")

if analysis:

    result = analysis["result"]

    output_video = Path(analysis["output_video"])
    landmark_csv = Path(analysis["landmark_csv"])
    frame_csv = Path(analysis["frame_csv"])

    st.divider()
    st.subheader("4. Processing Results")

    st.success("Video pose estimation completed.")

    st.write(f"**Session ID:** `{analysis['session_id']}`")

    r1, r2, r3 = st.columns(3)

    r1.metric(
        "Processed Frames",
        f"{result['processed_frames']:,}",
    )

    r2.metric(
        "Landmark Records",
        f"{result['landmark_records']:,}",
    )

    r3.metric(
        "Processing Speed",
        f"{result['processing_fps']:.2f} FPS",
    )

    st.write(
        f"**Processing time:** {result['elapsed_seconds']:.2f} seconds"
    )

    st.write(
        f"**Average inference time:** "
        f"{result['average_inference_seconds']:.4f} seconds/frame"
    )

    # ==================================================
    # ANNOTATED VIDEO
    # ==================================================

    st.divider()
    st.subheader("5. Annotated Video")

    if output_video.exists():

        st.video(str(output_video))

        st.caption(
            "The video contains the annotated pose-estimation output."
        )

    else:
        st.warning("Annotated video file was not found.")

    # ==================================================
    # DOWNLOAD REPORTS
    # ==================================================

    st.divider()
    st.subheader("6. Generated Reports")

    d1, d2 = st.columns(2)

    if landmark_csv.exists():
        with d1:
            st.download_button(
                "Download Landmark CSV",
                data=landmark_csv.read_bytes(),
                file_name=landmark_csv.name,
                mime="text/csv",
                use_container_width=True,
            )

    if frame_csv.exists():
        with d2:
            st.download_button(
                "Download Frame Summary CSV",
                data=frame_csv.read_bytes(),
                file_name=frame_csv.name,
                mime="text/csv",
                use_container_width=True,
            )

    st.caption(
        "These are pose-processing outputs. "
        "Movement detection and event validation are separate pipeline stages."
    )


# ==================================================
# FOOTER
# ==================================================

st.divider()

st.caption(
    "SAACHIVYA MEDICAL | Local Video Processing | "
    "Human review required"
)
