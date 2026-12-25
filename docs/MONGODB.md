# CallSentry database operations

## Atlas setup

1. Choose separate Atlas projects or clusters for development and production. Use database **callsentry** on each. Use a dedicated **callsentry_test** database for automated tests. The application requires a replica set or sharded deployment with multi-document transactions. It does not switch databases if Atlas is unreachable.
2. Create separate database users for runtime, initialization, testing and inspection. Scope each login to its own database. Prefer a custom runtime role granting find, insert, update and remove on the nine collections. A database-scoped readWrite role is another option. Grant the initializer collection listing, createCollection, collMod and createIndex permissions. The local initializer has dbAdmin and readWrite on one database. Never give production access to the test login.
3. Add only application egress IPs and approved administrator addresses to the [Atlas IP access list](https://www.mongodb.com/docs/atlas/security/ip-access-list/), or configure private access. Avoid unrestricted ingress. Obtain the [driver connection string](https://www.mongodb.com/docs/atlas/connect-to-cluster/) and percent-encode special characters in credentials. Use TLS with certificate verification. Production requires an authenticated SRV connection and S3_BUCKET.
4. From the repository root, copy .env.example to .env on a new checkout only. Keep the file owner-readable only. Set MONGODB_URI to the runtime URI, MONGODB_DB_NAME to callsentry and JWT_SECRET_KEY to the output of `openssl rand -hex 48`. Set ENV=development on a development cluster. Set S3_BUCKET and use an IAM role for deployment. Use a private DATA_DIR for local audio. Never expose credentials through VITE_ variables.
5. Initialize from a trusted workstation with the virtual environment activated. Supply a privileged URI for this process only. Example for Bash or zsh follows. The script creates missing collections, updates validators, creates indexes and verifies connectivity. Repeating it preserves records. It does not rewrite incompatible data. Review validator changes before applying them to a populated cluster.

```sh
python -m pip install -r backend/requirements.txt
printf 'Initializer URI (hidden) '
read -rs MONGODB_INIT_URI
export MONGODB_INIT_URI
python -m backend.scripts.initialize_database
python -m backend.scripts.create_indexes
unset MONGODB_INIT_URI
```

The separate indexes command is optional. Both commands default to the runtime URI when no initialization URI is supplied. Restart the API and Celery after configuration changes. Check `curl --fail http://127.0.0.1:8017/api/health`. If unavailable, check the network allowlist, DNS, URI encoding, certificate trust and user roles. The ping alone does not verify write permissions. Run the synthetic smoke test on an isolated development deployment.

## Switching from a local replica set

Stop the API and workers before switching. Keep a private backup of the local configuration. Replace MONGODB_URI with the Atlas runtime URI, remove the local MONGODB_CA_FILE override and remove any local MONGODB_INIT_URI from .env. Supply the Atlas initializer URI only during setup as shown above. Keep TEST_MONGODB_URI pointed at an isolated test database with its own appropriate TLS configuration. Initialization creates the structure only. It does not transfer local accounts, reports or audio. Plan a separate migration before switching users to a populated deployment.

## Compass

Use [Atlas Connect with Compass](https://www.mongodb.com/docs/atlas/compass-connection/). Enter a read-only connection string directly in Compass. Under callsentry, inspect the nine collections and the Validation and Indexes tabs. A safe first query in analyses is `{ "status": "completed" }` with projection `{ "status": 1, "risk_level": 1, "created_at": 1 }`. Avoid exporting transcripts and password hashes.

## Relationships

```mermaid
erDiagram
  USERS ||--|| USER_SETTINGS : owns
  USERS ||--o{ AUDIO_RECORDINGS : uploads
  USERS ||--o{ ANALYSES : requests
  USERS o|--o{ AUDIT_LOGS : generates
  AUDIO_RECORDINGS ||--o{ ANALYSES : supports
  ANALYSES ||--o| TRANSCRIPTS : produces
  TRANSCRIPTS ||--o{ TRANSCRIPTS : continues
  ANALYSES ||--o| ACOUSTIC_FEATURES : measures
  ANALYSES ||--o{ SCAM_INDICATORS : cites
  ANALYSES ||--o| REPORTS : publishes
  USERS {
    ObjectId _id PK
    string email UK
    string google_subject UK
    string password_hash
    int version
  }
  AUDIO_RECORDINGS {
    ObjectId _id PK
    ObjectId user_id FK
    string storage_key UK
    date expires_at
    date audio_deleted_at
  }
  ANALYSES {
    ObjectId _id PK
    ObjectId user_id FK
    ObjectId audio_id FK
    string status
    int progress
    int risk_score
  }
  TRANSCRIPTS {
    ObjectId _id PK
    ObjectId analysis_id UK
    ObjectId parent_analysis_id FK
    int part
    array segments
  }
  REPORTS {
    ObjectId _id PK
    ObjectId analysis_id UK
    ObjectId user_id FK
    date generated_at
  }
```

References use BSON ObjectId. Times use UTC BSON dates. The main transcript has a unique analysis_id. Overflow pieces use parent_analysis_id with a unique part number in the same collection. A 6 MiB text and segment target leaves room for BSON overhead. Indicators cite a segment ID and must reproduce text and timestamps present in the redacted transcript. Pattern redaction covers common credentials, emails and number sequences but can miss spoken numbers and names. The optional external narrative service receives only approved signal types, explanations, times and advice.

## Lifecycle and recovery

FastAPI opens one asynchronous pool per process in lifespan. Each Celery process reuses a client on its own event loop after fork. Each pool defaults to 30 connections per server. Set MONGODB_POOL_SIZE according to the number of processes. Dashboard totals and risk counts use aggregation. Search escapes user text before matching. Larger datasets may need a dedicated search index for substring queries.

One worker claims each pending job. Final status, transcript chunks, acoustic context, verified indicators, report and completion audit commit together. Unique indexes prevent duplicate results. Separate explicit start requests create independent analyses for available audio. Risk scores are provisional and acoustic_score remains null.

Recordings live in private S3 or the local development directory. Only audit_logs.expires_at uses a TTL index, with a 30-day policy. The scheduler runs every five minutes. It marks recordings unavailable before deleting the object, then records deletion. If storage fails, metadata stays available for cleanup retries. Multiple reports may share a recording. Removing one report preserves the others. Account deletion disables login, removes audio and cascades documents and linked logs. An anonymous deletion event remains. The scheduler retries pending deletions. Backups and previously exported files have independent retention rules. Encrypt backups, test restores in isolation and reconcile deletions before bringing restored data online.

## Testing and optional demonstration

Set TEST_MONGODB_URI for a separate replica set login scoped to callsentry_test with initialization permissions. Set MONGODB_CA_FILE only when using a private CA. Run `python -m pytest -q`. Tests force the test database, disable external providers and use temporary audio files. CI starts a disposable loopback-only replica set.

Use an isolated callsentry_demo database with ENV=development, local audio storage, a working Whisper model and a unique DEMO_PASSWORD of at least 16 characters supplied through a secret prompt. Initialize that database first. Run `python -m backend.scripts.seed_database`. The script creates synthetic-demo@example.com and analyzes the synthetic WAV. It refuses production, the main database, an existing demo account and S3. Remove the demo via account settings.
