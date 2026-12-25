# CallSentry project report

## Research question

Can a person trace a risk assessment back to the words a caller used? A second question concerns voice measurements. Does adding them help identify suspicious requests on recordings from different speakers?

The working prototype processes recordings after a call. The user chooses a file, previews it locally, confirms permission and starts the analysis. A background job produces a report. The main finding is a list of timestamped excerpts with points and explanations. Users can check the transcript against retained audio. A score by itself cannot establish whether fraud occurred.

## Architecture

```mermaid
flowchart LR
  A[Browser and WaveSurfer] -->|HTTPS| B[Caddy]
  B --> C[React SPA]
  B --> D[FastAPI]
  D --> E[(MongoDB Atlas)]
  D --> F[(Private S3 or local files)]
  D -->|Job ID| G[Redis]
  G --> H[Celery worker]
  H --> F
  H --> I[FFmpeg via PyAV]
  I --> J[Faster-Whisper]
  J --> K[Language rules and optional transformers]
  J --> L[Librosa, Praat and openSMILE]
  K --> M[Quality gate and scoring]
  L --> M
  M --> N[Report builder]
  N <-->|Optional structured signal labels and timestamps| O[OpenAI]
  N --> E
  P[Celery Beat] -->|Cleanup task| G
```

For a single-process demonstration the API schedules jobs in a one-thread pool and sweeps expired records every five minutes. Redis mode sends a job ID to Celery. Independent tasks inside a job extract textual and acoustic evidence concurrently. Polling reads committed stage names. The progress bar counts completed steps, so a long transcription can leave it stationary. A worker failure marks a recoverable job failed. A hard process crash can strand a job until expiry. This prototype lacks a distributed watchdog.

## Database relationships

See the [MongoDB collection diagram and lifecycle](MONGODB.md). Every user-owned artifact carries a BSON user identifier. The app stores Google identity bindings in the user document and uses transactions to register users with settings and publish reports with evidence.

## Analysis method

1. Validate extension, container, stream count and duration while decoding to mono 16 kHz PCM. Suppress low frequency rumble with a 75 Hz high-pass filter and scale the waveform without trimming silence. Preserve the source for RMS and clipping measurements.
2. Faster-Whisper emits timed segments. The confidence heuristic combines average log probability and the estimated chance of silence. It has no probability calibration. Speaker diarization is absent, so a warning quoted by a recipient may look like a request from the caller.
3. Apply English patterns for requests, identity claims, harmful consequences and pressure. Reject some nearby negations. A match preserves the original phrase and its segment interval. Optional local transformers tokenize speech text, count entity types and suggest an intent. They cannot change the score.
4. Estimate activity from short-time energy and pitch from voiced frames. Count internal pauses of at least 300 ms. Measure speech rate, spectral properties, 13 mean MFCCs, pitch variation and loudness. Praat estimates local jitter and shimmer on eligible recordings. Their interpretation is especially limited in mixed-speaker audio. Channel quality, noise and individual speaking style affect these measurements.
5. Return an inconclusive assessment for non-English speech, poor signal, fewer than five words or average confidence below 0.38. For eligible speech sum the configured points once per indicator type, capped at 100. The default ranges are 0–30 low, 31–70 moderate and 71–100 high. Acoustic values never add points.
6. Build advice from the detected requests. With an API key, the optional generator sees a fixed vocabulary of signal types, times, explanations and advice. The service validates the structured response, evidence indices and advice permutation before use. Citation validity cannot guarantee semantic accuracy. The default local path produces a rule summary plus a literal transcript excerpt. See the [evaluation](EVALUATION.md) for results.

## Privacy and limits

Only analyze authorized recordings. By default successful processing immediately removes original audio. Opt-in retention lasts up to seven days. Failed and abandoned audio expires one hour after upload. Disabling report retention gives an hour to review or explicitly save the result. Report expiry also removes any linked audio. Cleanup runs periodically and needs a running scheduler. Existing preferences apply when the job finishes.

Transcripts, filenames, descriptions and exports can contain personal information. Local storage relies on filesystem access controls and the host’s disk encryption. Production requires encrypted storage and a backup deletion policy. A previously issued signed URL can remain usable for up to two minutes unless the object is deleted. Copies downloaded by a user and historical database backups are outside the app’s deletion controls. Deleting history during processing cannot recall inputs already submitted for processing.

This student prototype needs operational review before handling sensitive real calls. Key gaps include independent privacy and security testing, resilient queue recovery, a calibrated benchmark, human review of generated claims, multilingual PDF fonts and validated speaker attribution. English PDF output is the tested path. The implementation does not monitor live calls.
