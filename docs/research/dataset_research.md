# Dataset Research Register

## Saachivya Medical - Body Movement & Repetitive Movement Observation

Research status: Initial investigation

## 1. Research objective

Identify legally accessible datasets suitable for:

- Human pose and keypoint tracking
- Repeated movement analysis
- Repetition cycle detection
- Event start and end timestamp estimation
- Observability and tracking reliability evaluation

The project must provide neutral movement observations only.
It must not infer clinical meaning or diagnose any condition.

## 2. Dataset comparison

### 2.1 RepCount

Official page:
<https://svip-lab.github.io/dataset/RepCount_dataset.html>

Reported contents:

- 1,451 videos
- 19,280 repetition annotations
- Part A: 1,041 YouTube videos
- Part B: volunteer-recorded exercise videos
- Repetition count and cycle locations on the time axis

Potential use:

- Repetition cycle detection
- Repetition counting
- Event timing evaluation

Limitations:

- General repetitive actions, not specifically our target population
- Video access and download requirements must be checked
- Review dataset terms before use

Initial decision: HIGH PRIORITY FOR INVESTIGATION

### 2.2 KTH Action Dataset

Official page:
<https://www.csc.kth.se/cvap/actions/>

Reported contents:

- 2,391 sequences
- 25 subjects
- Six action types
- Includes hand waving and hand clapping
- Approximately 25 FPS

Potential use:

- Initial pose tracking experiments
- Upper-body movement experiments
- Basic video processing tests

Limitations:

- Short clips and controlled backgrounds
- Non-commercial use restriction stated by the official page
- Does not provide the event-level repetition annotations we need

Initial decision: CANDIDATE FOR INITIAL EXPERIMENTS, SUBJECT TO TERMS

### 2.3 SSBD

Official page:
<https://rolandgoecke.net/research/datasets/ssbd/>

Reported contents:

- 75 videos
- Three movement categories
- XML annotations
- Original videos are not distributed in the dataset package

Potential use:

- Domain-specific research
- Temporal movement observation research

Limitations:

- Original videos must be accessed through external URLs
- Academic, non-commercial, not-for-profit licence
- Requires privacy and access review

Initial decision: RESEARCH REFERENCE; DO NOT DOWNLOAD VIDEOS YET

### 2.4 ASDPose

Research paper:
<https://jamanetwork.com/journals/jamanetworkopen/fullarticle/2823635>

Reported contents:

- Skeletal representations
- 7,352 manually annotated movement segments
- Data from 319 behavioural assessments involving 241 children

Potential use:

- Skeletal-sequence research
- Understanding movement segment annotations

Limitations:

- Raw videos are not included
- Sensitive research data and access conditions must be reviewed

Initial decision: RESEARCH REFERENCE, NOT A VIDEO INPUT DATASET

### 2.5 StimASD

Repository:
<https://github.com/iris-zhaoyx/StimASD>

Reported contents:

- 520 clips
- Eight categories
- Fine-grained spreadsheet annotations
- Annotations include occurrence time, duration and body parts

Potential use:

- Understanding temporal and body-part annotations
- Investigating movement event representation

Limitations:

- Repository contents must be inspected
- Public video download availability is not yet verified
- Usage licence must be confirmed

Initial decision: INVESTIGATE ACCESS AND TERMS

## 3. Preliminary dataset strategy

Primary repetition research candidate:

- RepCount

Initial general movement experiments:

- KTH, subject to licence compliance

Domain-specific research references:

- SSBD
- ASDPose
- StimASD

No dataset is approved for project training until:

1. Files and annotations are inspected.
2. Licence and usage terms are reviewed.
3. Video availability is verified.
4. Relevance to the project requirements is assessed.
5. Privacy and consent requirements are satisfied.

## 4. Important separation

Training data:
Data used to fit model parameters.

Validation data:
Data used to select parameters and thresholds.

Test data:
Data reserved for final independent evaluation.

Research reference:
A dataset or paper used to understand the problem, even if its data cannot be used for training.

## 5. Next research tasks

- Inspect RepCount download structure and annotation format.
- Verify access and terms for KTH.
- Inspect SSBD XML annotation format and licence.
- Inspect StimASD repository files and paper.
- Investigate additional pose/keypoint datasets.
- Prepare a dataset suitability decision before downloading.

## 6. Safety and privacy

- Do not upload identifiable child videos to public cloud notebooks.
- Do not commit sensitive videos to GitHub.
- Obtain required consent and permissions.
- Keep outputs neutral and observational.
- Do not produce diagnosis, screening verdicts or clinical interpretations.
