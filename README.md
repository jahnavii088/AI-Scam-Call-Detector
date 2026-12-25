# AI Scam Call Detector

<!-- Replace planned-stack badges with build and release badges when those workflows exist. -->
![Project status](https://img.shields.io/badge/status-planning-lightgrey)
![Frontend](https://img.shields.io/badge/frontend-React%20(planned)-61DAFB?logo=react&logoColor=white)
![Backend](https://img.shields.io/badge/backend-FastAPI%20(planned)-009688?logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/Python-planned-3776AB?logo=python&logoColor=white)
![License](https://img.shields.io/badge/license-not%20specified-lightgrey)

An explainable, multimodal concept for analyzing recorded phone calls for potential scam indicators. This repository currently contains project documentation only; the application, integrations, and machine-learning pipeline have not yet been implemented.

> **Important:** This tool is intended to support user awareness, not to determine guilt or establish that a caller committed fraud. Acoustic patterns alone cannot prove fraudulent intent. Any eventual assessment should be treated as uncertain, reviewed in context, and never used as the sole basis for a consequential decision.

## Table of Contents

1. [Project Title](#ai-scam-call-detector)
2. [Project Overview](#project-overview)
3. [Problem Statement](#problem-statement)
4. [Project Objectives](#project-objectives)
5. [Key Features](#key-features)
6. [System Architecture](#system-architecture)
7. [System Workflow](#system-workflow)
8. [Technology Stack](#technology-stack)
9. [Application Pages](#application-pages)
10. [Requirements and Prerequisites](#requirements-and-prerequisites)
11. [Installation and Quick Start](#installation-and-quick-start)
12. [Frontend Setup](#frontend-setup)
13. [Backend Setup](#backend-setup)
14. [Environment Variables](#environment-variables)
15. [Docker Setup](#docker-setup)
16. [Project Directory Structure](#project-directory-structure)
17. [Configuration](#configuration)
18. [Scam Risk Classification](#scam-risk-classification)
19. [API Endpoints](#api-endpoints)
20. [Application Usage](#application-usage)
21. [Team Roles and Responsibilities](#team-roles-and-responsibilities)
22. [Datasets](#datasets)
23. [Model Training and Evaluation](#model-training-and-evaluation)
24. [Testing](#testing)
25. [Cloud Deployment](#cloud-deployment)
26. [Privacy and Security](#privacy-and-security)
27. [Troubleshooting](#troubleshooting)
28. [Project Limitations](#project-limitations)
29. [Future Enhancements](#future-enhancements)
30. [Contributing Guidelines](#contributing-guidelines)
31. [License](#license)
32. [Contact](#contact)

## Project Overview

AI Scam Call Detector is a proposed AI-powered web application that analyzes **recorded audio supplied by a user** for signals that may be associated with phone scams. The intended analysis combines conversational content, speech characteristics, and contextual behavioral indicators to produce a risk estimate with human-readable explanations.

The project brings together Generative AI, natural language processing (NLP), computational paralinguistics, speech processing, and cloud technologies. The intended output is an aid to judgment: it is not a law-enforcement tool, identity verifier, or guarantee that a call is safe or fraudulent.

**Implementation status:** The repository currently contains this README only. All application capabilities and architecture described below are planned and have not been verified in a running implementation.

## Problem Statement

Phone scams can use urgency, impersonation, requests for money or credentials, and other forms of social engineering. People may have difficulty recognizing these signals, especially during stressful conversations. A tool that organizes evidence from a recording could help users review a conversation and find points that merit caution.

Automated analysis also has significant limits. Legitimate conversations can contain urgency or unusual speech, while scams can be calm and well-rehearsed. Accents, recording quality, language, disability, and context can affect model outputs. The system must communicate uncertainty and avoid presenting statistical signals as proof.

## Project Objectives

- Design a workflow for analyzing user-provided call recordings.
- Explore combined textual and acoustic indicators for scam-risk estimation.
- Provide traceable explanations and timestamped evidence for an assessment.
- Present practical, non-coercive safety recommendations.
- Protect recordings, transcripts, account data, and analysis reports.
- Evaluate performance and limitations before making claims about reliability.

## Key Features

The following are **planned capabilities**, not features currently available in this repository.

| Capability | Intended behavior | Status |
|---|---|---|
| Audio upload | Accept MP3, WAV, and M4A recordings with size and format validation | Planned |
| Audio preprocessing | Normalize audio and optionally reduce noise while preserving the original | Planned |
| Transcription | Generate speech-to-text output with timestamps where supported | Planned |
| Language analysis | Identify potentially suspicious phrases and scam-related conversational patterns | Planned |
| Acoustic analysis | Extract features such as MFCCs, pitch, energy, speaking rate, and pauses | Planned |
| Scam-type classification | Suggest a possible category when evidence and model support are sufficient | Planned |
| Multimodal assessment | Combine textual and speech-derived evidence with calibrated uncertainty | Planned |
| Risk score | Display an intended 0–100 estimate with explanations and caveats | Planned |
| Evidence highlighting | Link selected transcript passages to timestamps in the recording | Planned |
| Safety recommendations | Offer general next steps tailored to observed indicators | Planned |
| Visualizations | Show an interactive waveform and analysis summaries | Planned |
| Accounts and history | Authenticate users and manage their reports | Planned |
| Cloud processing and storage | Process recordings and reports using access-controlled cloud services | Planned |

## System Architecture

The diagram describes a **proposed** architecture, not deployed infrastructure.

```mermaid
flowchart LR
	U[User] --> FE[React web application]
	FE -->|Authenticated upload and requests| API[FastAPI service]
	API --> VAL[Validation and audio preprocessing]
	VAL --> STT[Speech-to-text service or model]
	VAL --> ACO[Acoustic feature extraction]
	STT --> NLP[Text and scam-pattern analysis]
	ACO --> FUS[Multimodal risk assessment]
	NLP --> FUS
	FUS --> EX[Explanation and safety guidance]
	API --> DB[(PostgreSQL: users and report metadata)]
	API --> OBJ[(Private object storage: audio, if enabled)]
	EX --> API
	API --> FE
	API -. Proposed deployment .-> AWS[AWS services]
```

The eventual implementation should minimize retained audio, isolate user data, and make any external AI processing and retention behavior explicit. Storage, model providers, and retention policies have not yet been selected or configured.

## System Workflow

This is the intended user and processing flow. Every analysis step remains subject to implementation and validation.

```mermaid
flowchart TD
	A[User signs in] --> B[Selects a supported recording]
	B --> C{File passes validation?}
	C -- No --> D[Show actionable validation error]
	C -- Yes --> E[Secure upload and preprocessing]
	E --> F[Transcribe speech]
	E --> G[Extract acoustic features]
	F --> H[Analyze language and conversation patterns]
	G --> I[Analyze speech characteristics]
	H --> J[Combine evidence and estimate uncertainty]
	I --> J
	J --> K[Generate risk estimate and explanation]
	K --> L[Show transcript highlights, visualizations, and safety guidance]
	L --> M[User reviews, exports, or deletes the report]
```

## Technology Stack

These are proposed technologies supplied during project planning. Their presence in this table does not mean they are installed or integrated in the current repository.

| Layer | Proposed technologies |
|---|---|
| Frontend | React.js, Tailwind CSS, Axios, Recharts, WaveSurfer.js |
| Backend | Python, FastAPI, Uvicorn |
| Speech-to-text, Generative AI, and NLP | Whisper, Hugging Face Transformers, LangChain, an LLM API if selected |
| Machine learning and data | PyTorch, scikit-learn, NumPy, Pandas |
| Speech processing | Librosa, openSMILE, SciPy, FFmpeg |
| Database | PostgreSQL |
| Cloud | AWS EC2, S3, RDS, IAM, CloudWatch |
| DevOps | Docker, Git, GitHub Actions |
| Testing | Pytest; frontend test tooling remains to be selected |

## Application Pages

Planned screens for a future implementation:

| Page | Purpose | Status |
|---|---|---|
| Sign in / account creation | Authenticate a user | Planned |
| Dashboard | Start an analysis and view recent reports | Planned |
| Upload and analysis | Select a recording and follow processing status | Planned |
| Report details | Review score, explanation, transcript, timestamps, and waveform | Planned |
| Analysis history | Find, review, and delete prior reports | Planned |
| Account and privacy settings | Manage account and data-retention options | Planned |

## Requirements and Prerequisites

No application runtime requirements are currently defined: the repository has no frontend or backend source, package manifests, dependency lockfiles, or deployment configuration.

The following prerequisites are **anticipated for the proposed stack only** and should be pinned to supported versions when implementation begins:

- Git.
- Node.js and npm for the planned React application.
- Python and pip for the planned FastAPI service.
- FFmpeg if the selected audio-processing workflow requires it.
- PostgreSQL for persistent application data if database-backed accounts and reports are implemented.
- Docker and Docker Compose only if container configuration is added.
- Appropriate credentials and permissions for any external AI or cloud services that are eventually selected.

## Installation and Quick Start

There is no runnable application to install yet. The repository currently contains only `README.md`; cloning it retrieves the project documentation, not a working detector.

```bash
git clone https://github.com/jahnavii088/AI-Scam-Call-Detector.git
cd AI-Scam-Call-Detector
```

No frontend, backend, database, or analysis service can currently be started from this checkout. Setup commands will be added when corresponding source code and dependency manifests exist.

## Frontend Setup

**Not available yet.** No frontend source, `package.json`, or build configuration is present. React.js, Tailwind CSS, Axios, Recharts, and WaveSurfer.js are proposed choices, not verified dependencies. Do not run `npm install` or `npm run dev` in this repository expecting an application to start.

## Backend Setup

**Not available yet.** No Python package configuration, FastAPI application, or Uvicorn entry point is present. Python, FastAPI, and Uvicorn are proposed choices, not installed or verified dependencies.

## Environment Variables

No environment variables are currently defined because no application or service configuration exists. Do not add real credentials to this repository. When implementation begins, document each required variable, provide a safe example file containing placeholders only, and keep local secrets out of version control.

Potential future configuration categories include database connectivity, authentication secrets, audio-storage settings, and external AI provider credentials. Their names, formats, and providers have not been selected.

## Docker Setup

**Not available yet.** This repository does not contain a `Dockerfile`, Compose file, or containerized services. Docker commands are intentionally omitted until the actual images, ports, services, and configuration are defined.

## Project Directory Structure

Current tracked project structure:

```text
AI-Scam-Call-Detector/
└── README.md
```

No source directories or configuration files are currently present. A future structure should be documented here after it exists in the repository rather than presented as implemented prematurely.

## Configuration

There is no application configuration to describe yet. Supported audio limits, model selection, thresholds, storage policies, account settings, and deployment settings remain undecided. Any future defaults should be documented alongside validation rules and privacy implications.

## Scam Risk Classification

The planned interface may show an aggregate estimate from 0 to 100. No scoring algorithm, thresholds, calibration procedure, or trained classifier currently exists, so the project does **not** presently classify calls.

Any future score should be described as a model-dependent risk estimate, not the probability that a caller is committing fraud unless it has been calibrated and validated for that interpretation. Explanations should separate observed evidence (for example, a timestamped phrase) from model inference. A low score must not be presented as proof that a call is safe; a high score must not be presented as proof of fraud. Acoustic patterns alone cannot prove fraudulent intent.

Risk bands, if introduced, must be chosen from validation evidence, documented with their intended meaning, and evaluated for false positives, false negatives, language and population coverage, and recording-quality effects. No numeric band thresholds are asserted here.

## API Endpoints

No API server or endpoints have been implemented. The following table is a **design checklist only**; these paths and methods are not currently callable and may change during implementation.

| Proposed operation | Possible method and path | Status |
|---|---|---|
| Create an analysis from an audio upload | `POST /api/v1/analyses` | Not implemented |
| Check analysis processing status | `GET /api/v1/analyses/{analysis_id}` | Not implemented |
| List the authenticated user's analyses | `GET /api/v1/analyses` | Not implemented |
| Retrieve a report and transcript | `GET /api/v1/analyses/{analysis_id}/report` | Not implemented |
| Delete an analysis and associated data | `DELETE /api/v1/analyses/{analysis_id}` | Not implemented |
| Create or authenticate an account | To be selected | Not implemented |

Request schemas, authentication, authorization, error responses, upload limits, and retention behavior must be specified before publishing an API contract.

## Application Usage

The application cannot currently be used because no user interface or processing backend is implemented. The expected future flow is to authenticate, upload a recording, review the analysis and its uncertainty, inspect highlighted evidence in context, and choose whether to retain or delete the report.

Users should be able to verify the recording's consent and lawful handling before upload. They should not treat an automated report as legal, financial, or emergency advice.

## Team Roles and Responsibilities

The project is planned by four B.Tech students in Artificial Intelligence and Data Science. Individual names and contact details were not provided.

| Team member | Focus area | Planned responsibilities |
|---|---|---|
| Member 1 | Generative AI | NLP, scam-indicator detection, and classification |
| Member 2 | Generative AI | Explainable AI, multimodal risk assessment, and recommendations |
| Member 3 | Cloud AI | Application integration, APIs, database, security, and cloud deployment |
| Member 4 | Computational Paralinguistics and Speech Processing | Audio preprocessing, acoustic feature extraction, transcription, and speech analysis |

These roles describe the proposed division of work and do not imply that the listed components have been completed.

## Datasets

No dataset has been selected, downloaded, or added to this repository. No dataset provenance, license, consent basis, language coverage, or label quality can therefore be claimed.

Before using any audio data, the team should verify that collection and processing are lawful, consent and usage rights are adequate, sensitive information is protected, and dataset licenses permit the intended research and distribution. Record dataset provenance, labeling methodology, known biases, and train/validation/test separation. Do not commit private call recordings or other personal data to Git.

## Model Training and Evaluation

No model has been trained or evaluated for this project, and no accuracy or performance metrics are available.

A future evaluation plan should:

- Define the prediction target and label criteria before training.
- Separate speakers, calls, and sources across splits to reduce leakage.
- Establish simple baselines before multimodal models.
- Report class-sensitive measures such as precision, recall, F1, confusion matrices, and calibration, with dataset limitations.
- Assess false-positive and false-negative costs, language coverage, accents, demographic effects where ethically and lawfully measurable, and robustness to recording quality.
- Evaluate explanations for faithfulness and usefulness rather than fluency alone.
- Document model versions, data provenance, preprocessing, thresholds, and reproducibility details.

These are recommended evaluation practices, not results or completed project procedures.

## Testing

No tests or test configuration are currently present. Pytest is a proposed backend testing tool; frontend test tooling has not been selected.

Future tests should cover upload validation, audio preprocessing, timestamp alignment, API authorization, storage isolation, deletion behavior, error handling, and model-pipeline integration. Any reported test command should be added only after the relevant project configuration exists.

## Cloud Deployment

AWS EC2, S3, RDS, IAM, and CloudWatch are proposed cloud services only. No account, infrastructure, deployment pipeline, or hosted application is configured by this repository. There is no live demo.

Before deployment, define data residency and retention, encryption in transit and at rest, least-privilege access, secret management, network boundaries, monitoring without unnecessary sensitive-content logging, backup and deletion procedures, and incident response. Deployment claims should be updated only after they can be verified.

## Privacy and Security

Call recordings and transcripts may contain highly sensitive personal information. A future implementation should use privacy-by-design controls, including:

- Clear user notice and a lawful basis for processing before upload.
- TLS for network traffic and encryption at rest for retained data.
- Strict user-level access control for recordings and reports.
- Short, documented retention periods and reliable deletion of associated objects and derived data.
- Minimal collection and access logging that avoids recording audio, transcripts, tokens, or secrets unnecessarily.
- Secure secret storage and rotation; no credentials committed to source control.
- Validation and resource limits for uploaded files, plus isolation of media processing.
- Disclosure when third-party AI services receive data, including their retention and processing terms.
- Security review before production deployment.

These are design requirements, not controls currently implemented or audited in this repository. Users should not upload recordings unless they have the right to do so and understand how a future service processes them.

## Troubleshooting

| Situation | Explanation / next step |
|---|---|
| There is no app to launch | Expected at this stage: only the README is present. Application setup is not yet available. |
| `npm install` reports no `package.json` | No frontend project has been added. |
| Python cannot import FastAPI or Uvicorn | No backend dependencies or application have been added. |
| Docker cannot find a Dockerfile or Compose file | Container configuration has not been added. |
| There are no API routes to call | The API is a proposal and has not been implemented. |
| A badge or stack item appears to promise an available feature | Stack badges and technology lists indicate planned choices, not implementation status. |

## Project Limitations

- The repository is documentation-only; there is no executable application.
- No models, datasets, API, authentication, storage, deployment, or tests are implemented.
- There are no measured performance results or calibrated risk thresholds.
- Speech recognition and acoustic analysis can be affected by noise, language, accent, speaking style, and device quality.
- Model outputs can be incomplete, biased, or wrong; fluent explanations do not guarantee correct reasoning.
- Scam tactics and legitimate communication patterns overlap. Acoustic patterns alone cannot establish intent or prove fraud.
- Recording, uploading, and processing calls may raise consent, privacy, and legal concerns depending on jurisdiction.

## Future Enhancements

The following items are planned and unchecked; none is represented as completed.

- [ ] Implement a minimal frontend and backend with documented local development setup.
- [ ] Define a privacy-preserving data and consent strategy before selecting datasets.
- [ ] Build upload validation, preprocessing, and transcription with timestamp handling.
- [ ] Evaluate text-only, acoustic-only, and multimodal baselines.
- [ ] Add calibrated uncertainty, evidence-linked explanations, and user-centered safety guidance.
- [ ] Implement authentication, report history, export, and deletion controls.
- [ ] Add automated tests, continuous integration, and dependency/security checks.
- [ ] Add containerization and a reviewed cloud deployment configuration.
- [ ] Assess language coverage, accessibility, fairness, and performance under realistic recording conditions.

## Contributing Guidelines

Contributions and academic feedback are welcome. As implementation begins:

1. Open an issue describing the proposed change, problem, or evaluation question.
2. Keep changes scoped and avoid committing recordings, credentials, personal data, or generated reports containing sensitive content.
3. Include tests and update documentation for behavior that is actually implemented.
4. Document data provenance and license constraints for datasets or model assets.
5. Avoid claims of fraud detection accuracy, safety, or fairness without appropriate evidence.
6. Submit a pull request with a concise summary, validation performed, and any privacy or security implications.

No contribution-specific tooling or automated checks are configured yet.

## License

No license has been specified. Until a license is added to the repository, reuse and redistribution permissions should not be assumed. The project maintainers should select an appropriate license and add its complete text before describing the project as open source.

## Contact

This project is associated with the GitHub repository [jahnavii088/AI-Scam-Call-Detector](https://github.com/jahnavii088/AI-Scam-Call-Detector). Individual team names, email addresses, and other contact details have not been provided. Please use the repository's issue tracker for project questions when it is available.
