# CallSentry

**Hear beyond the words.**

CallSentry analyzes recorded calls and shows which phrases affected a provisional risk score. It combines local Faster-Whisper transcription, English language rules and speech measurements. An optional OpenAI integration can explain the observations. Treat the result as a prompt for review. Even a high score cannot establish intent, and a low score can miss a scam.

[Demo video](docs/CallSentry-demo.mp4) · [Presentation](docs/CallSentry.pptx) · [Project report and architecture](docs/PROJECT.md) · [Evaluation](docs/EVALUATION.md) · [API](docs/API.md) · [AWS deployment](docs/DEPLOY.md) · [Figma reference](https://www.figma.com/design/731RlW9jvtsdwXogOmLEuK/CallSentry?node-id=3-779)

## MongoDB Atlas

The application uses PyMongo Async and nine validated collections. See the [Atlas and Compass setup guide](docs/MONGODB.md) for credentials, initialization and the relationship diagram.

## Quick start

Use Python 3.12 and Node.js 22. Run commands from the repository root. On this Mac the virtual environment, frontend packages, local database and tiny Whisper weights are already prepared. Start the API and Vite in separate terminals. For a clean installation first run the setup block.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
npm ci --prefix frontend
# On a new checkout only, keep any existing .env.
test -f .env || cp .env.example .env
# Configure .env and supply the initializer URI as described in docs/MONGODB.md.
python -m backend.scripts.initialize_database
```

Terminal one

```sh
.venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8017
```

Terminal two

```sh
npm run dev --prefix frontend -- --port 5177
```

Open [CallSentry](http://localhost:5177). Create an account, choose **Analyze a call**, select [the synthetic example](frontend/public/example.wav), preview the waveform and confirm permission. Start analysis. The first job may download model weights and initialize speech libraries. Keep internet access available for the first model download. PyAV includes FFmpeg libraries on supported wheel platforms. If the model is already downloaded, set WHISPER_MODEL to the local CTranslate2 directory. Use a single local API process for development.

The landing page labels its illustrative example. The workspace uses real account data. Audio preview takes place in the browser. After upload, follow the job in history or wait for the detailed report. Enable retention in **Privacy & settings** before uploading to use playback from report timestamps. Audio is otherwise deleted after successful processing. Reports include transcripts and stay until deletion by default. For temporary reports, disable report retention. See [retention details](docs/PROJECT.md#privacy-and-limits).

## Runtime configuration

Keep .env and .local private. Use [the template](.env.example). Do not expose credentials through Vite. Restart the API and workers after changes.

| Variable | Purpose |
|---|---|
| MONGODB_URI | Private Atlas SRV URI |
| MONGODB_DB_NAME | callsentry on the selected cluster |
| MONGODB_POOL_SIZE | Maximum connections per server per process, default 30 |
| JWT_SECRET_KEY | Generate a private value with openssl rand -hex 48 |
| REDIS_URL | Enables Celery and shared rate limits. Otherwise the API schedules work locally |
| ENV | Set production only behind HTTPS. Enables Secure cookies and requires an explicit secret |
| DATA_DIR, S3_BUCKET, AWS_DEFAULT_REGION | Local storage path or private bucket and region. Use an IAM role in AWS |
| MAX_MB, MAX_SECONDS | Defaults 25 MiB and 900 seconds. Keep the proxy BODY_LIMIT above the file limit for multipart overhead |
| WHISPER_MODEL | tiny in the template, base if unset. Local path or Faster-Whisper model name |
| LOW_MAX, MODERATE_MAX, RISK_WEIGHTS | Provisional cutoffs and optional JSON overrides such as {"Urgency":16} |
| OPENAI_API_KEY, OPENAI_MODEL | Optional structured narrative for scored calls with evidence. The default model is gpt-4o-mini. Without a key or on validation failure the service uses a local summary |
| SMTP_HOST, SMTP_PORT, SMTP_FROM, SMTP_USER, SMTP_PASSWORD, PUBLIC_URL | STARTTLS delivery for reset links. PUBLIC_URL must be the frontend origin without a trailing slash. The reset endpoint reports unavailable until configured |
| NER_MODEL, INTENT_MODEL | Optional local Hugging Face token classification and zero-shot NLI directories. Install ai/optional.txt separately and select compatible weights. Leave both blank for the rule path |

The included design adapts the supplied Figma prototype. Four screens were directly inspected. Upload, preview, progress, history and settings follow the shared components and written requirements. Preview and upload share one route. Sign-in uses real registration in place of the prototype’s demo login.

## Containers and workers

Initialize Atlas first. Use a Docker-accessible Atlas connection, set WHISPER_MODEL=tiny, configure PUBLIC_URL for the frontend, then run `docker compose up --build`. Open [the containerized app](http://localhost:8080). Compose runs Caddy, FastAPI, Redis, a worker and the cleanup scheduler. Stop with `docker compose down`. The HTTP configuration is for private development. See the [AWS guide](docs/DEPLOY.md) for HTTPS and S3.

If REDIS_URL is set outside Docker, start both processes below in addition to Uvicorn. On macOS use the solo pool.

```sh
celery -A backend.app.workers.jobs:celery worker --pool=solo -l INFO
celery -A backend.app.workers.jobs:celery beat -s .local/beat -l INFO
```

## Verification

Set TEST_MONGODB_URI to a dedicated test login scoped to callsentry_test. With the virtual environment active, run the backend checks and production frontend build. The browser tests and smoke test need the local servers running. The real transcription test uses the synthetic English WAV. On macOS the Playwright configuration uses Chrome. CI uses Chromium.

```sh
python -m pytest -q
npm run build --prefix frontend
npm test --prefix frontend
python tests/smoke.py
```

Never point tests at production. See [the evaluation instructions](docs/EVALUATION.md#reproduction) to regenerate model comparisons. To record a new silent walkthrough, run `cd frontend && npx playwright install ffmpeg && node demo.mjs` while the local servers are running. The script writes docs/demo.webm.

Local checks cover MongoDB replica set transactions, Redis and Celery processing, browser upload, playback, history, report downloads and deletion. External OpenAI and optional transformer tests use controlled responses. Live Atlas, SMTP, AWS, Docker and hosted CI require separate verification. No project-wide redistribution license has been selected.

## Google sign-in

For local Vite development, use http://localhost:5177 as the Google web client's authorized JavaScript origin. Register http://localhost:8017/api/auth/google/callback as the exact authorized redirect URI. Open the frontend using localhost throughout the flow.

Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in the private root .env file. Set PUBLIC_URL=http://localhost:5177 and GOOGLE_REDIRECT_URI=http://localhost:8017/api/auth/google/callback. For Compose, use the public web origin with the configured port for both URLs, appending /api/auth/google/callback to the redirect only. Production requires HTTPS. Keep credentials in a secret manager and inject them into the backend. Apply migrations with # Configure .env and supply the initializer URI as described in docs/MONGODB.md.
python -m backend.scripts.initialize_database and restart the API after configuration changes.

Choose **Continue with Google** on the login or registration page. If you already use a password for that email, sign in with it once and select **Link Google account** in Privacy & settings. Google-only accounts can set a password through the email reset flow if SMTP is configured. Rotate a disclosed secret in Google Cloud and replace the server value before disabling the previous secret.
