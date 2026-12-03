
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st


# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]

REPORTS_DIR = ROOT / "outputs" / "reports"
EVENTS_DIR = ROOT / "outputs" / "events"

SESSION_FILE = REPORTS_DIR / "real_video_session_analytics.csv"
REGION_FILE = REPORTS_DIR / "real_video_region_analytics.csv"
EVENT_FILE = EVENTS_DIR / "real_video_event_validation.csv"


st.set_page_config(
    page_title="SAACHIVYA MEDICAL",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="expanded",
)


# --------------------------------------------------
# CUSTOM STYLING
# --------------------------------------------------

st.page_link(
    "pages/1_Video_Analysis.py",
    label="Video Analysis",
    icon="🎥",
)


st.markdown(
    """
    <style>
    .stApp {
        background-color: #F5F7FB;
    }

    [data-testid="stSidebar"] {
        background-color: #10243A;
    }

    [data-testid="stSidebar"] * {
        color: #FFFFFF;
    }

    .main-title {
        font-size: 30px;
        font-weight: 750;
        color: #142D4E;
        margin-bottom: 0;
    }

    .subtitle {
        color: #64748B;
        font-size: 14px;
        margin-top: 5px;
    }

    .section-title {
        color: #142D4E;
        font-size: 20px;
        font-weight: 700;
    }

    div[data-testid="stMetric"] {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        padding: 18px;
        border-radius: 12px;
    }

    .notice {
        background: #EAF2FF;
        border-left: 4px solid #3974C6;
        padding: 12px 16px;
        border-radius: 6px;
        color: #24466D;
        font-size: 13px;
    }

    </style>
    """,
    unsafe_allow_html=True,
)



# --------------------------------------------------
# DATA LOADING
# --------------------------------------------------

@st.cache_data
def load_csv(path, modified_time):
    return pd.read_csv(path)


def load_data(path):
    if not path.exists():
        return None

    return load_csv(str(path), path.stat().st_mtime)


session_df = load_data(SESSION_FILE)
region_df = load_data(REGION_FILE)
event_df = load_data(EVENT_FILE)


# --------------------------------------------------
# SIDEBAR
# --------------------------------------------------

with st.sidebar:
    st.markdown("## 🩺 SAACHIVYA")
    st.caption("MEDICAL OBSERVATION SYSTEM")

    st.divider()

    st.markdown("### NAVIGATION")

    st.page_link("Home.py", label="Dashboard", icon="🏠")

    st.markdown(
        """
        **Coming next**
        - Video Analysis
        - Live Monitoring
        - Movement Timeline
        - Event Review
        - Reports
        - Settings
        """
    )

    st.divider()

    st.caption("LOCAL PROCESSING")
    st.caption("Observation-support system")


# --------------------------------------------------
# HEADER
# --------------------------------------------------

st.markdown(
    '<p class="main-title">Dashboard</p>',
    unsafe_allow_html=True,
)

st.markdown(
    '<p class="subtitle">Body Movement & Repetitive Movement Observation</p>',
    unsafe_allow_html=True,
)

st.write("")

st.markdown(
    """
    <div class="notice">
    This application provides movement observation support.
    Algorithmic candidates require human review and are not medical diagnoses.
    </div>
    """,
    unsafe_allow_html=True,
)

st.write("")


# --------------------------------------------------
# VALIDATE DATA
# --------------------------------------------------

if session_df is None:
    st.error(
        "Session analytics file not found. "
        "Please run the session analytics pipeline first."
    )
    st.stop()

if session_df.empty:
    st.error("Session analytics file is empty.")
    st.stop()

if region_df is None:
    st.error("Body-region analytics file not found.")
    st.stop()

if event_df is None:
    st.error("Event validation file not found.")
    st.stop()


session = session_df.iloc[0]

required_session_columns = [
    "session_id",
    "video_duration_seconds",
    "analysable_duration_seconds",
    "unavailable_duration_seconds",
    "frame_analysability_percentage",
    "landmark_observability_percentage",
    "candidate_count",
    "confirmed_event_count",
    "pending_review_count",
    "tracking_warning_count",
]

missing_columns = [
    column for column in required_session_columns
    if column not in session_df.columns
]

if missing_columns:
    st.error(f"Missing session columns: {missing_columns}")
    st.stop()


# --------------------------------------------------
# SESSION INFORMATION
# --------------------------------------------------

st.markdown("### Session Overview")

col1, col2 = st.columns([2, 1])

with col1:
    st.markdown(f"**Session ID:** `{session['session_id']}`")

with col2:
    st.markdown("**Data source:** Real video")


# --------------------------------------------------
# METRIC CARDS
# --------------------------------------------------

m1, m2, m3, m4 = st.columns(4)

m1.metric(
    "Video Duration",
    f"{session['video_duration_seconds']:.2f} sec",
)

m2.metric(
    "Analysable Duration",
    f"{session['analysable_duration_seconds']:.2f} sec",
)

m3.metric(
    "Frame Analysability",
    f"{session['frame_analysability_percentage']:.2f}%",
)

m4.metric(
    "Landmark Observability",
    f"{session['landmark_observability_percentage']:.2f}%",
)


st.write("")


# --------------------------------------------------
# EVENT METRICS
# --------------------------------------------------

st.markdown("### Movement Candidate Overview")

e1, e2, e3, e4 = st.columns(4)

e1.metric(
    "Candidates",
    int(session["candidate_count"]),
)

e2.metric(
    "Confirmed Events",
    int(session["confirmed_event_count"]),
)

e3.metric(
    "Pending Reviews",
    int(session["pending_review_count"]),
)

e4.metric(
    "Tracking Warnings",
    int(session["tracking_warning_count"]),
)


st.divider()


# --------------------------------------------------
# BODY REGION OBSERVABILITY
# --------------------------------------------------

st.markdown("### Body Region Observability")

if "body_region" in region_df.columns and (
    "observability_percentage" in region_df.columns
):
    region_chart = px.bar(
        region_df,
        x="body_region",
        y="observability_percentage",
        text="observability_percentage",
        labels={
            "body_region": "Body Region",
            "observability_percentage": "Observability (%)",
        },
        range_y=[0, 100],
        color="observability_percentage",
        color_continuous_scale="Blues",
    )

    region_chart.update_traces(
        texttemplate="%{text:.2f}%",
        textposition="outside",
    )

    region_chart.update_layout(
        height=380,
        plot_bgcolor="white",
        paper_bgcolor="white",
        coloraxis_showscale=False,
        margin=dict(l=20, r=20, t=30, b=20),
    )

    st.plotly_chart(region_chart, use_container_width=True)

else:
    st.warning("Body-region observability columns are unavailable.")


# --------------------------------------------------
# MOVEMENT CANDIDATE TABLE
# --------------------------------------------------

st.divider()

st.markdown("### Movement Candidates")

if event_df.empty:
    st.info("No movement candidates are available.")
else:
    display_columns = [
        "candidate_id",
        "landmark",
        "candidate_start_seconds",
        "candidate_end_seconds",
        "candidate_status",
        "validation_status",
        "review_decision",
    ]

    available_columns = [
        column for column in display_columns
        if column in event_df.columns
    ]

    st.dataframe(
        event_df[available_columns],
        use_container_width=True,
        hide_index=True,
    )


# --------------------------------------------------
# OBSERVABILITY INFORMATION
# --------------------------------------------------

st.divider()

st.markdown("### Session Observability")

o1, o2 = st.columns(2)

with o1:
    st.metric(
        "Unavailable Duration",
        f"{session['unavailable_duration_seconds']:.3f} sec",
    )

with o2:
    st.metric(
        "Analysable Duration",
        f"{session['analysable_duration_seconds']:.3f} sec",
    )


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "SAACHIVYA MEDICAL | Local observation-support application"
)

st.caption(
    "Machine-generated candidates are not confirmed events. "
    "Human review is required. No clinical diagnosis is performed."
)
