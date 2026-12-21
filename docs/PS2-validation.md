# SAACHIVYA MEDICAL · PS2 local prototype

Use Video Analysis and Live Monitoring in the existing React app. The tracked upload mode is the default. Single detection remains posture only. Each upload or live session gets a separate session ID. The optional shared session ID groups related observations. Use only a non-identifying code. Live WebSocket URLs can appear in logs.

## Local acceptance checklist

1. With the WSL environment active, run `python -B -m unittest discover -s tests`, `(cd frontend && npm run build)` and `python -B -m scripts.verify_ps2_upload`. The last command needs the original authorised walking sample, both installed ONNX models, ffmpeg and ffprobe. It runs in a temporary directory. Compare the 489 frames, nine tracker IDs and 58 confirmed frames for ID 002 with the historical replay.
2. Run `python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000`. In another terminal run `cd frontend && npm run dev -- --host 127.0.0.1 --port 5173 --strictPort`. Use the displayed local URL. Verify with internet disconnected after setup.
3. In Video Analysis, choose the walking sample, select multi-person tracking and confirm permission. After processing, select ID 002 under Review track below the player. Check 58/489, switch to another track and back, and seek a gap. Every track should cover the full video including unavailable time. A track can fragment or swap people. Confirm the participant visually. The walking recording is a short-coverage control and cannot validate sensitivity.
4. Use an authorised adult volunteer for a positive example. Capture a steady, well-lit frontal view, both shoulders and wrists visible. Include rest, several seconds of comfortable repetitive hand movement and a period with a hidden wrist. Note actual times independently before looking at results. Test both saved and live input. For live, allow camera access, press Start then Stop. Choose the corresponding ID. Check the marker, candidate description, confidence, cycles, timing and playback against the recording. If an expected event is missed, document it. Never force thresholds to produce an event.
5. Test simultaneous arm movement, stationary footage and dropped tracking. Check that hidden intervals and short signals contribute no analysable time for that region. Compare the number of candidates across regions and the union of time occupied. A visible analysed signal with zero candidates is distinct from an unavailable rate.
6. Enter a correction with its reason or dismiss a candidate. Export JSON before leaving or changing jobs. Confirm the two separate sections for machine output and reviewer entries. The original event remains unchanged. Use Save decisions to persist changes locally. Live replay exists in memory until navigation, reload or a new session. Exported JSON contains timing and observations only. New completed uploads are indexed locally for reopening after restart.
7. Record outcomes, failures, laptop and model versions. Keep separate recordings for future validation. Automated tests do not establish clinical or real-world accuracy.

## Interpretation

The torso signal is the projected hip midpoint relative to the shoulder midpoint. Other regions are 2D joint positions relative to that midpoint. Scale is shoulder width. The system cannot infer depth reliably or distinguish every cause of occlusion. Check source video before labelling occlusion. Grey includes missing, unsupported and short observations. Low light and blur can degrade tracking. Automatic cause-specific occlusion, lighting and blur labels have not been validated.

Each track is a separate review target. Analysable time is the union of the supported smoothed intervals for any region. Unavailable time is the remainder of the recording including smoothing edges. Events per minute use that union. Simultaneous regions count as separate candidates but their overlapping time counts once. A null rate means inadequate support. Do not add track durations together to estimate a participant's session length.

Detector settings use a three-second minimum continuous span, three cycles, and the existing rhythm and amplitude checks. Supported frequency is capped at the smaller of 5 Hz and 44% of the sample rate. Rates below 4 fps are unsupported. Live timing uses server receipt time and resampling within continuous visible runs only. Live counts are provisional and may change at Stop. Confidence uses experimental signal evidence, with High at 80 and Medium at 60 on the existing 0–100 scale. It is not a calibrated probability. Every candidate needs human review. No diagnosis or inference of cause.

## Local privacy

Use authorised footage only. Obtain parent or guardian consent before recording or processing a child. Use a private local account and loopback servers. Do not expose the unauthenticated prototype to a network. Restrict local file access. Keep uploads, annotated video, session database, reports and notes out of Git and shared sync folders. Delete demo data after review according to the approved retention policy, including copies in backend/uploads, backend/results, the session database and Downloads. Do not rely on closing a tab to erase disk files. Live review stops around 90 seconds or at 64 MiB of annotated JPEGs. Session metadata can remain in SQLite. A qualified reviewer must define the protocol and validate the system before any care use.

## Experimental slow elbow review for recorded video

New tracked uploads with verified timing at 10 fps or higher can include
slow_elbow_reviews. Verify each proposed interval and the participant in
the player. Corrections and dismissals are exported with reviewer notes.
Legacy reports have no extra field. Live review uses the separate timing rules below.

The signal is vertical displacement of both elbows relative to the shoulder
midpoint, scaled by shoulder width. This does not measure joint flexion.
Both elbows must sustain each high and low phase for 200 ms at least 0.20
shoulder widths above or below the midpoint. Two adjacent high-low-high
periods must each exceed 2 s and last at most 10 s, with a period ratio
at most 1.35 and the low phase between 15% and 85% of each period.
Periods require at least 85% paired samples and no more than 150 ms of
consecutive missing frames. No interpolation. A gap breaks phase support.
These heuristics cannot rule out cuts, pose errors or ID swaps.

Compare a slow bilateral sequence against a stationary clip, a single lift,
a track switch and occlusion. Verify that standard rates, region coverage
and occupied time exclude these low-confidence suggestions. A review may
overlap a standard event. Do not add the counts. Validate with independently
annotated recordings before relying on this experimental signal.

### Live slow elbow review

Live review uses server receipt timestamps. Any frame without paired elbow
support on the chosen track or a receipt interval over 250 ms splits the
sequence. Each high or low phase needs at least three samples over 200 ms.
Missing frames in a live review refer only to processed frames. The server
cannot count skipped camera frames. Real camera accuracy is unverified.

For a local test with permission, keep both shoulders and elbows in frame.
Check the framing message, record three comfortable slow raises and returns
over about 15 seconds and press Stop. Select the track, review the timing
and export notes before navigating away. Compare with still footage and
a deliberate interruption. Do not count provisional and final results twice.

## Shared ID acceptance check

Enter the same code, for example PS2-001, before a tracked upload and a live
session. Export each separately before leaving its page. Check matching
machine_output.shared_session_id and different machine_output.session_id
values. Check the shared code on both event types and exported reviewer
entries. Leave the field empty for an independent recording. Verify that
invalid characters prevent starting. Single-person posture mode stores
only the session metadata. Original CSVs retain local run IDs.

Other teams can use the same case-sensitive code as a join key. Clocks
remain relative to each recording. This does not align recordings, grant
access, identify people or send data to other systems.

## Session history

Video Analysis shows the 100 most recent local sessions. Search the displayed
records by filename, run ID or shared code. Older uploads and camera sessions
show metadata only. Closing the browser discards live replay and unsaved
decisions. Export notes before switching runs. Existing files remain on disk.
Use Delete run only after checking the confirmation scope.

Process a new tracked upload, restart the backend and refresh the page.
Open the completed run from history. Verify the same run ID, metrics, track
selector, evidence playback and report. Test a single-person upload separately.
A missing output prevents reopening. A processing status left behind after
an interrupted job does not mean that the job resumed.

## Local reviewer decisions and deletion

Save decisions explicitly. SQLite keeps the latest revision for each run.
Machine reports remain unchanged. Conflicting revisions are rejected. Export
unsaved changes before reloading. Live event IDs, regions, track and timing
are retained for validation, without storing camera imagery. Saved decisions
are accessible in Video Analysis under Session history. Older decisions in
previous browser sessions are not recovered.

DELETE /api/v1/sessions/{id} now requires scope=record-and-files for indexed
uploads or scope=record for other runs. The latter removes metadata and notes
only. Old or failed upload media may need separate cleanup. Active sessions
are blocked. Indexed removal targets named results and the local upload copy.
Downloaded exports and source videos outside app storage remain. File deletion
is not transactional. Close playback and retry if the OS blocks cleanup.
