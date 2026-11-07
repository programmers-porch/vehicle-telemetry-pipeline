# Changelog

## 2026-11-07
- Initialised repository, `.gitignore`, `.env.example`.
- Phase 1: added telemetry generator (5 vehicles, anomaly injection, S3 key layout) and S3 uploader.
- Added 13 pytest tests for the generator and uploader (mocked boto3); all passing.
- Added `PROJECT_STATE.md` for session continuity.
