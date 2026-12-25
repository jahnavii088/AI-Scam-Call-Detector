# CallSentry API

Interactive schema at [Swagger UI](http://127.0.0.1:8017/docs) and [OpenAPI JSON](http://127.0.0.1:8017/openapi.json). All paths below use /api. Use JSON except where specified. Send X-CallSentry with value 1 on every write. In Swagger UI select Authorize and enter 1. The server uses same-origin HttpOnly access and refresh cookies. Send cookies with requests and refresh once after a 401. Login, registration and refresh set both cookies. Logout invalidates the user's current token version on every device.

| Method | Path | Input or result |
|---|---|---|
| GET | /health | Stage names, upload limits and AI availability |
| POST | /auth/register | full_name, email, password of 10–128 characters |
| POST | /auth/login | email, password |
| POST | /auth/refresh, /auth/logout | Refresh cookie |
| POST | /auth/forgot-password | email, needs SMTP |
| POST | /auth/reset-password | token, password |
| GET, PATCH, DELETE | /users/me | Read, change full_name or supply password and current_password, or erase the account |
| GET, PATCH | /settings | Partial preferences including retain_audio, retain_reports, audio_retention_days (0–7), preferred_language, theme and notifications (boolean or nested analysis_completed and email_notifications) |
| POST | /audio/upload | Multipart file, consent=true, optional description and language auto/en/hi/te. Include Content-Length. Returns id and duration in seconds |
| GET, DELETE | /audio/{id} | Audio bytes or short-lived S3 redirect, or remove audio only |
| DELETE | /audio | Remove all recordings |
| POST | /analysis/start | JSON audio_id. Returns analysis id |
| GET | /analysis/{id}/status | id, status and optional error |
| POST | /analysis/{id}/retry | Retry a failed job while its audio exists |
| GET, DELETE | /analysis/{id}, /reports/{id} | Analysis detail or permanent deletion, including linked audio |
| GET, DELETE | /reports | User history, newest first, or delete all history |
| POST | /reports/{id}/save | Remove expiry on a completed report |
| GET | /reports/{id}/download | PDF attachment |
| GET | /dashboard/statistics, /dashboard/risk-distribution | Total, distribution and UTC activity counts |
| GET | /dashboard/recent | Five latest jobs |

Report routes use the analysis ID. Pending results include status, filename and duration. A completed result adds language, segments, flags, acoustic metrics, score, category and narrative. Times are seconds from the start. Timestamps in the database use UTC. Use q for literal case-insensitive filename or description search, risk_level for low, moderate, high or inconclusive, date for a UTC day (YYYY-MM-DD) and sort for newest, oldest or score. GET /reports returns the requested page as an array with X-Total-Count in the headers. Pages start at 1, and limit defaults to 20 with a maximum of 100. Identifiers are 24-character BSON ObjectId strings. The API maps stored status and risk codes to existing display labels. Status includes current_stage and progress based on completed stages. GET /health pings MongoDB and returns 503 on database failure.

Common failures include 401 for expired authentication, 403 for missing write headers, 404 for missing or inaccessible records, 409 for invalid job state, 410 for deleted audio, 413 for oversized uploads, 422 for invalid input, 429 for rate limits and 503 for missing email configuration. During failure the status endpoint returns Failed with a user-facing error. Keep retries within the upload retention window.

## Google sign-in

- GET /api/auth/google/config reports whether the server has Google sign-in enabled.
- POST /api/auth/google/start?destination=dashboard returns a Google authorization URL and sets a short-lived HttpOnly flow cookie. Other destinations are upload and settings. Settings requires an authenticated user and links a Google identity with the same verified email.
- GET /api/auth/google/callback handles Google's redirect. The backend checks the state, exchanges the authorization code using PKCE and verifies the ID token and nonce. Successful sign-in issues CallSentry session cookies. The database stores the Google subject binding without retaining Google access or refresh tokens.

Use the same hostname throughout the flow. Do not log callback query parameters at a proxy.
