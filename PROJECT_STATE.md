# Project State

## Last Updated
2026-12-04 16:15 IST

## Current Phase
Phases 1-4 complete locally. Phase 5 (S3): bucket configuration VERIFIED and upload via `aws s3 cp` VERIFIED (Python `s3_uploader.py` not yet run against real S3). Phases 6-10 not started (each needs cost explanation + user confirmation). Phase 11 (docs) can proceed locally.

## Overall Status
IN PROGRESS

## Completed
- [x] Repo, `.gitignore`, `.env.example`, `pytest.ini`
- [x] Phase 1: generator (`generator/generator.py`) — IMPLEMENTED, TESTED
- [x] Phase 1: `generator/s3_uploader.py` — IMPLEMENTED, TESTED with mocked boto3 only. NOT VERIFIED against real S3.
- [x] Phase 2: ETL core (`etl/config.py`, `validator.py`, `transformer.py`, `alerts.py`) — IMPLEMENTED, TESTED
- [x] Phase 2: `etl/lambda_function.py` — IMPLEMENTED, TESTED locally with fake S3 + real local PostgreSQL. NOT DEPLOYED, NOT triggered by real S3.
- [x] Phase 4: `api/` (database.py, schemas.py, models.py, app.py) - IMPLEMENTED, TESTED, VERIFIED on a real local uvicorn server against local PostgreSQL (all 6 endpoints, 404/422/503 paths). NOT deployed to EC2.
- [x] Phase 3: `etl/schema.sql` + `etl/db.py` — IMPLEMENTED, TESTED, VERIFIED against a real local PostgreSQL 16 (schema idempotent; duplicate readings skipped; transaction rollback; redelivery-safe alerts)

## In Progress
- [ ] Phase 11 (local part): README.md, docs/design.md, docs/architecture.md, docs/troubleshooting.md

## Next Task
00000000. E2E VERIFIED (user-reported 2026-12-04 ~20:50 IST): fixed run_generator.sh pushed via deploy/ and run on EC2 through SSM (Status Success, 3 batches x 5 readings, uploaded with s3 cp). API totals went readings 4 -> 19 (+15, all accepted), alerts unchanged at 2 (no anomaly/threshold hit in this run, so the alert path was not exercised again; it was verified earlier). Full chain EC2 generator -> S3 -> Lambda ETL -> private RDS -> API on EC2 is VERIFIED. NEXT: Phase 9 CloudWatch alarms (needs user confirmation: small cost, SNS email), Phase 10 Terraform, Phase 11 docs; decide EC2 cleanup (96_delete_ec2.ps1) once API/E2E evidence is captured. Meter: EC2 ~$0.40/day + RDS ~$0.69/day.
00000000000000000. 2026-12-07 ~09:35 IST: GITHUB PUSH DONE (user: https://github.com/programmers-porch/vehicle-telemetry-pipeline, 83 commits, main). Incident: user's home dir C:\Users\Admin is itself a git repo; my git commands ran there by mistake (user ran from the wrong folder); undone (am --abort, stray origin removed, no sensitive files tracked). Repo now lives at C:\dev\vehicle-telemetry-pipeline. RDS had been STOPPED by the user at some point and was restarted by the user 2026-12-07 ~09:20 IST (available again; billing ~$0.69/day). User said 'start Phase B'. DECISION: do free pre-flight FIRST (terraform init/validate/plan locally + docker demo + CI result) BEFORE deleting anything, so the working manual stack is not destroyed until Terraform is known to plan cleanly. Explicit 'confirm delete RDS' STILL REQUIRED before any RDS/stack delete. Fixed compose: no host port for db (would clash with local PostgreSQL 18); patch update-2 to send.
0000000000000000. 2026-12-06 ~15:40 IST: USER WANTS TO CLOSE THE 4 'NOT PROVEN' ITEMS (Terraform apply, real alarm firing, CI + Docker demo run, API running). PLAN presented, awaiting 'confirm delete RDS' + cost OK: (A, free) user installs Terraform + Docker, runs terraform init/validate/plan, docker compose up, pushes to GitHub for CI. (B, billable ~3h ~0.05 USD/hr) tear down manual stack in order RDS delete -> 97 -> 95 -> 98 -> 99 (first real runs of those scripts), then terraform apply (create_ec2=true, new bucket name, force_destroy=true, password from DPAPI file via TF_VAR), invoke db-admin init, verify E2E + API via EC2, REAL alarm test, then terraform destroy and verify empty. Real alarm test idea (HYPOTHESIS, verify): sync-invoke telemetry-etl with an S3 event for a nonexistent raw/ key; role has no s3:ListBucket so S3 returns 403 AccessDenied (not NoSuchKey), which is NOT in PERMANENT_S3_CODES => S3ReadError => Lambda Errors metric => telemetry-etl-errors alarm. If confirmed it is also a design finding: missing objects are retried not skipped; document it in design.md/troubleshooting. Terraform change: added opt-in var force_destroy (bucket) + tracked .terraform.lock.hcl; patch telemetry-update-1.patch (2 commits on top of zip commit 59e8e19) sent via git am.
000000000000000. 2026-12-05 ~21:00 IST: HISTORY REWRITTEN (80 commits, author Varad Lawate; bucket suffix, expiry date and exact credit scrubbed from all history; backup in sandbox scratchpad). Clean zip with history SENT to user (vehicle-telemetry-pipeline.zip, remote removed). Showcase artifact published (private, owner must share). Doc 'Showcasing the Vehicle Telemetry Pipeline' created. NEXT: user pushes to GitHub (adds CI badge after first run); then TEARDOWN on explicit 'confirm delete RDS' (RDS still running ~$0.69/day; 95 alarms, 97 lambda stack, 98 network, 99 bucket not yet run). Commits after the zip export exist only here.
00000000000000. 2026-12-05 ~20:38 IST: EVIDENCE BATCH received (user-run read-only): DB 5 vehicles/19 readings/2 alerts (HIGH_RPM CRITICAL x1, INVALID_GPS WARNING x1); 5 ETL Summary lines (09:04Z 4/1 rej, 09:21Z redelivery dup 4, 15:19Z x3 all accepted, alerts 0 => explains alerts staying at 2); RDS private+encrypted; Lambdas Active in VPC; S3 trigger raw/ .json; BPA all true; 5 raw objects 6524 bytes; all 4 alarms OK. Written to docs/evidence.md. User gave commit author 'Varad Lawate' + email (email NOT stored in repo files; use only in git metadata). Added LICENSE (MIT), CI workflow, Mermaid README, local demo (docker-compose + scripts/local_demo.py + 2 tests; 168 pass with DB, 140 pass/28 skip without). NEXT: rewrite history (author, scrub bucket suffix/credit/expiry), zip, send, showcase artifact, then teardown on 'confirm delete RDS'. RDS still running.
0000000000000. 2026-12-05 ~13:15 IST: 4 CloudWatch alarms CREATED and configuration VERIFIED (user-reported table: etl-duration OK, etl-errors OK, rds-cpu-high OK, rds-free-storage-low INSUFFICIENT_DATA = just created, no datapoint yet). Forced set-alarm-state on telemetry-etl-errors -> ALARM 'manual test' (returns to OK on next evaluation). Real-metric triggering NOT tested. 0.40 USD/month. Delete: 95_delete_alarms.ps1 (NOT RUN). Phase 9 live part DONE. NEXT: teardown (user must say 'confirm delete RDS'): RDS delete, then 97, 95, 98, 99; final secrets/Git check. Optional first: re-check etl-errors back to OK and free-storage off INSUFFICIENT_DATA.
000000000000. 2026-12-05 ~13:05 IST: Alarm price VERIFIED (user-run Price List): 0.10 USD per standard alarm-month, Sydney => 4 alarms 0.40 USD/month. User supplied the pricing as the 'live alarms' path. Sent infra/manual/06_create_alarms.ps1 commands (4 alarms: telemetry-etl-errors, telemetry-etl-duration, telemetry-rds-cpu-high, telemetry-rds-free-storage-low; no SNS) + set-alarm-state test; delete script 95_delete_alarms.ps1 (NOT RUN). Alarms NOT yet confirmed created.
00000000000. 2026-12-05 ~13:01 IST: EC2 DELETION VERIFIED by user-run read-only checks: instance terminated, no tagged EBS volumes, no telemetry-api-sg, no telemetry-api-role, no /telemetry/* parameters. Only RDS still bills (~$0.69/day). User has not yet chosen between live CloudWatch alarms and teardown.
0000000000. 2026-12-05 ~12:57 IST: EC2 STACK DELETED (user-run 96_delete_ec2.ps1, all steps completed without errors: instance shutting-down then terminated via wait, API SG + RDS 5432 rule removed, role/profile removed, 4 /telemetry/* SSM params deleted). Independent read-only re-checks not yet pasted (esp. describe-volumes to confirm the EBS volume is gone). EC2 billed ~16h (~$0.27 total). RDS still running (~$0.69/day). Deploy packages remain in S3 deploy/ (KBs). Remaining local files: telemetry-api-key.dpapi (unused now), keep or delete.
000000000. 2026-12-05 ~12:20 IST: USER CHOSE OPTION A (delete EC2 now, keep RDS briefly). Sent infra/manual/96_delete_ec2.ps1 (first run; NOT yet confirmed run) + 5 read-only verify commands; WAITING for the user's output. Meanwhile (repo only, no AWS): Phase 10 Terraform written in infra/terraform (IMPLEMENTED, parse-checked with python-hcl2 + 14 static guard-rail tests in tests/test_terraform_static.py incl. mutation checks; NOT terraform validate/plan/apply: binary download blocked in sandbox). Phase 11 docs written: README.md, docs/design.md, docs/deployment.md, docs/troubleshooting.md (no separate architecture.md; diagram is in README). Full suite: 140 passed/26 skipped without DB (incl. 14 terraform tests). OPEN: (1) confirm EC2 stack deleted; (2) Phase 9 live alarms not created (code only); needs cost check + user confirmation; (3) scripts 96-99 unverified; (4) RDS still running ~$0.69/day: delete only on explicit 'confirm delete RDS'; (5) user to run `terraform validate/plan` locally if desired; (6) final secrets/Git check; (7) optional: ETL log summary to explain alerts staying at 2.
00000000. FULL END-TO-END VERIFIED (user-reported 2026-12-05 ~12:13 IST): after the s3-cp fix, generator on EC2 (3 batches x 5 vehicles) uploaded to raw/ -> S3 trigger -> ETL Lambda -> RDS -> API with key. Readings 4 -> 19 (+15, none rejected); alerts stayed 2 (not investigated; Lambda log summary not checked). Instance patched via deploy/run_generator.sh. COST NOTE: EC2 + public IP + EBS have been running since ~20:42 IST 2026-12-04 (~$0.40/day) in addition to RDS (~$0.69/day). Waiting for user decision on Phase 9 alarms and teardown timing.
0000000. E2E generator test (2026-12-04 ~20:47 IST): FAILED, nothing uploaded, no data changed (readings=4 alerts=2). Cause: run_generator.sh used `aws s3 sync`, which needs s3:ListBucket; EC2 role intentionally lacks it. Fix (not widening IAM): use `aws s3 cp --recursive` (PutObject only). Repo fixed in infra/ec2/bootstrap.sh + infra/ec2/run_generator.sh; instance patched via deploy/run_generator.sh pending user run. Lesson for docs/troubleshooting.md.
000000. EC2 CREATED and API VERIFIED (user-reported 2026-12-04 ~20:45 IST; instance launched ~20:42 IST, billing since then ~$0.40/day): t4g.micro AL2023 arm64 in ap-southeast-2c, IMDSv2 required, profile attached, public IP present, SSM PingStatus Online. Bootstrap installed API as systemd unit telemetry-api (secrets read from SSM at start, never on disk). VERIFIED over the public IP: /health = ok/db up; /api/vehicles without key = 401; with key = total 5; /api/alerts total 2. Known quirk: Windows PowerShell 'charmap' error when printing SSM command output containing a unicode arrow (set $env:PYTHONIOENCODING='utf-8' / chcp 65001); not an AWS fault. NEXT: run generator on EC2 (run_generator.sh via SSM) to verify EC2->S3->Lambda->RDS->API end to end; then Phase 9 alarms, Phase 10 Terraform, Phase 11 docs. Cleanup: 96_delete_ec2.ps1 (NOT RUN) + RDS delete only on explicit 'confirm delete RDS'.
00000. 2026-12-04 20:38 IST: Batch 3 VERIFIED (telemetry-api-sg 8000 from owner IP only; RDS SG 5432 from Lambda SG + API SG, none open to internet; SSM params /telemetry/{api_key,db_password}=SecureString, db_host=String, bucket=String). Batch 3b: api.zip/generator.zip uploaded to deploy/ (user-reported). User replied 'confirm EC2' (billing approved: t4g.micro, public IPv4, 8 GB gp3, ~$0.40/day). Batch 4 = run-instances sent; EC2 creation time to be recorded when verified. Cleanup: infra/manual/96_delete_ec2.ps1 (NOT RUN).
0000. Batch 2 DONE and VERIFIED (user-reported 2026-12-04 20:28 IST): IAM role `telemetry-api-role` (managed AmazonSSMManagedInstanceCore + inline telemetry-api-access: s3:GetObject deploy/*, s3:PutObject raw/*, ssm:GetParameter /telemetry/*) and instance profile `telemetry-api-profile` exist. Design: DB password/API key/DB host go in SSM Parameter Store under /telemetry/ (SecureString, free standard tier). NEXT: Batch 3 = security group telemetry-api-sg (8000 from user IP only), RDS SG rule 5432 from API SG, SSM parameters. Still nothing billable.
000. EC2 PLAN (2026-12-04, user said yes to API key + to continuing): t4g.micro AL2023 arm64, 8 GB gp3, SG open on 8000 only from user's IP, SSM Session Manager (no SSH), API_KEY enabled. VERIFIED prices (user-run Price List, Sydney): t4g.micro $0.0106/hr, public IPv4 $0.005/hr, gp3 $0.096/GB-mo; t4g.micro FreeTierEligible=true. EC2 side ~$0.40/day, plus RDS ~$0.69/day = ~$1.09/day. Batch 1 DONE (user-reported): API key generated locally (43 chars, DPAPI file telemetry-api-key.dpapi in user profile, never shown), user IP captured in a session variable. NO EC2 resources created yet; batch 4 (run-instances) needs one more explicit confirmation.
00. USER CHOSE OPTION C (2026-12-04 15:07 IST local): keep `telemetry-db` RUNNING for the next phase (API on EC2). Meter ~$0.69/day continues. Do NOT create EC2 until the user has seen the plan/cost and confirms.
0. (earlier) (2026-12-04 ~15:20 IST local): the planned INTEGRATION SESSION IS COMPLETE (S3 -> trigger -> ETL Lambda -> private RDS write + idempotent redelivery, all VERIFIED). Per user conditions 6 and 7 the agent must now ASK the user
   what to do with the RDS instance `telemetry-db` (running since ~14:15 IST after an earlier stop/start; ~$0.69/day): (A) stop it (~$0.09/day, auto-restarts after 7 days -> resume or delete by 7 days after stopping),
   (B) delete it (ONLY on the user's explicit "confirm delete RDS"; Lambdas/trigger would then fail on new uploads), or (C) keep running for the next phase. Agent recommendation: stop it if continuing within a week, else delete.
   Remaining phases after that: 8 EC2 + API deployment (cost + public IPv4 + auth decision first), 9 CloudWatch alarms/SNS, 10 Terraform, 11 docs (README, design, architecture, deployment, troubleshooting).
1. DONE 2026-12-04: S3 upload test VERIFIED (user-reported): `raw/2026/12/04/telemetry_033127.json` (1338 bytes) uploaded with `aws s3 cp`; head-object shows ServerSideEncryption AES256 + a VersionId; anonymous HTTPS GET returned 403.
   OPTIONAL later: run `s3_uploader.py` (boto3 credential chain with the user's sign-in method is untested).
2. Phase 6/7 planning IN PROGRESS (nothing created). Research 2026-12-04 (AWS pages + one third-party estimate):
   - Free Plan: account CLOSES on its own 6 months after opening (user's expiry <expiry date>) or when credits run out; no charges unless upgraded; workloads cannot scale beyond credits.
   - AWS pages do NOT state which RDS instance classes / EC2 types are Free-Plan eligible, nor public IPv4 charges. Eligibility unconfirmed; creation of an ineligible class should fail rather than bill (unconfirmed).
   - Third-party estimate (bytebase.com, NOT AWS): db.t4g.micro PostgreSQL in Sydney ~ $18/month compute only (2 vCPU, 1 GiB); storage/backups extra. 24/7 for ~5 months would burn most of the $120 credit.
   - Proposed strategy: build -> verify end-to-end within days -> delete RDS/EC2 (keep scripts; Terraform in Phase 10 recreates on demand). Alternative: keep running (costly).
   - DECISION (user, 2026-12-04): BUILD -> VERIFY -> DELETE (not always-on). Every resource needs a tested delete path; delete RDS/EC2 after verification.
   - DISCOVERY DONE (user-reported 2026-12-04, read-only): ap-southeast-2 has the DEFAULT VPC (172.31.0.0/16) with 3 default subnets (2a, 2b, 2c); NO RDS instances, NO EC2 instances,
     NO NAT gateways (nothing stray billing). db.t4g.micro orderable for Postgres up to 18.x. (VPC/subnet IDs intentionally NOT stored in the repo; look them up dynamically with
     `aws ec2 describe-vpcs --filters Name=isDefault,Values=true`.)
   - USER ASKED (10:00 IST) for 3 verifications before any RDS creation: (1) db.t4g.micro supports the chosen PG version in ap-southeast-2 (only 18.x confirmed so far; 16.x NOT yet confirmed),
     (2) eligibility under the user's ACTUAL Free account plan, (3) full cost breakdown. Findings so far (unofficial unless stated):
     - Official AWS price list for Sydney could not be fetched (shell proxy 403; page fetch returned binary). So NO official Sydney price is known.
     - Third-party: db.t4g.micro PG Sydney ~$18/mo (~$0.025/hr, bytebase); us-east-1 $0.016/hr and gp3 $0.115/GB-mo (selfhost.dev, us-east-1 only); backups free up to 100% of provisioned storage;
       Database Insights standard $0; public IPv4 $0.005/hr (matters for EC2 later, not private RDS/Lambda); NAT Gateway never free.
     - New Free Plan accounts have NO 750-hour RDS allowance (that is the legacy 12-month tier for pre-2025-07-15 accounts): usage just consumes credits. RDS/EC2 instance-class eligibility under the Free Plan is NOT documented in sources read.
     - AWS CLI `aws freetier get-account-plan-state` returns accountPlanType FREE/PAID, accountPlanStatus, remaining credits, expiry (region not stated in docs; probably us-east-1).
     - Estimate (labelled estimate): ~$0.70/day all-in while RDS runs (compute ~$0.60 + storage ~$0.09 + cents) -> ~$2 for 3 days, ~$5 for 7 days, ~$21 for 30 days.
     - RESULTS (user-reported 2026-12-04): engine versions 16.11-16.16 exist in ap-southeast-2. VERIFIED: db.t4g.micro can order PostgreSQL 16.11-16.16 with gp3 storage, min storage 20 GB
       (describe-orderable-db-instance-options). Planned engine version: 16.16 (newest 16.x). Free-plan CLASS eligibility is still unconfirmed (only the create call tests it).
     - `aws freetier get-account-plan-state --region us-east-1` (works): accountPlanType FREE, status ACTIVE, remaining credits about 120 USD, expires <expiry date>. (Account id not stored.)
       Confirms the plan only, NOT RDS instance-class eligibility; the only real test is the create call (expected to fail without billing if disallowed - unconfirmed).
     - OFFICIAL prices (AWS Price List API, Sydney, user-run): RDS PostgreSQL db.t4g.micro Single-AZ = $0.025/hr; gp3 Single-AZ = $0.138/GB-month (Multi-AZ = $0.276).
       => 20 GB gp3 = $2.76/mo ($0.091/day); compute $0.60/day; total ~$0.69/day -> ~$2.07 / 3 days, ~$4.84 / 7 days, ~$20.7 / 30 days; 24/7 until plan expiry (155 days) ~ $107 of the ~$120 credit.
       Backups free up to 100% of provisioned storage (standard RDS rule; not re-verified from the price list). CloudWatch Logs prices NOT yet pulled (expected cents).
     - STAGE 1 APPROVED (user: "go", 2026-12-04): free networking commands issued via `infra/manual/02_create_network.ps1` (SGs telemetry-lambda-sg / telemetry-rds-sg, DB subnet group
       telemetry-db-subnets, S3 gateway endpoint). VERIFIED (user-reported 2026-12-04): RDS SG has exactly one ingress rule (tcp 5432 from the Lambda SG); Lambda SG has no ingress; DB subnet group Complete across 2a/2b/2c; S3 gateway endpoint available (attached to the main route table of the default VPC). All tagged Project=vehicle-telemetry. No cost incurred. Delete path: `infra/manual/98_delete_network.ps1` (after RDS/Lambdas are gone).
       Later commands must look resources up by NAME (no IDs stored). All resources tagged Project=vehicle-telemetry.
     - NEXT (stage 2, needs a SEPARATE explicit user confirmation): create RDS `telemetry-db` - postgres 16.16, db.t4g.micro, gp3 20 GB, Single-AZ, encrypted, --no-publicly-accessible,
       subnet group telemetry-db-subnets, SG telemetry-rds-sg, backup retention 1 day, db name `telemetry`, master user `telemetry_admin`, password generated LOCALLY by the user (never shared with the agent),
       no performance insights / enhanced monitoring, deletion protection off. Meter ~ $0.69/day starts at creation. Delete: `aws rds delete-db-instance --db-instance-identifier telemetry-db --skip-final-snapshot --delete-automated-backups` (destructive; confirm first).
     - STAGE 2 APPROVED by the user ("confirm RDS", 2026-12-04 ~09:35 IST local) with CONDITIONS (binding):
       1. Password generated locally by the user; NEVER in chat, source, Git, logs or this file.  2. Never upgrade the account Free Plan -> Paid.
       3. If creation fails, do NOT choose a larger instance or enable extra paid features (stop and report).  4. Report actual RDS status/config after creation.
       5. Verify Lambda-to-RDS connectivity and a test DB write.  6. Keep the DB running ONLY for the planned integration-testing session.
       7. Ask for explicit confirmation BEFORE deleting the DB.  8. Record creation date + cleanup instructions here, with no credentials or account IDs.
       Process: commands in SMALL BATCHES; each command is shown to the user before they run it.
     - RDS creation date: NOT YET CREATED (record here when created). Batch 1 DONE (user-reported): 32-char password generated locally; DPAPI-encrypted copy saved as `telemetry-db-pass.dpapi` in the user's Windows profile (outside the repo; user must not delete it). The password itself was never shown to the agent. Batch 2 DONE (create-db-instance). Batch 3 = wait for `available` + verify configuration + capture endpoint into a local variable (not pasted).
     - LAMBDA PLAN (in progress, small batches, each command shown first): zip `build/lambda.zip` REBUILT (python3.13/arm64; includes db_admin.py + schema.sql) and SENT to the user (save as lambda.zip).
       Functions: `telemetry-db-admin` (handler db_admin.handler: {"action":"init"|"status"}) and `telemetry-etl` (handler lambda_function.lambda_handler), both in the default VPC (3 subnets) with SG telemetry-lambda-sg,
       arm64 / python3.13 (to confirm with user), role `telemetry-lambda-role` (managed AWSLambdaVPCAccessExecutionRole + inline s3:GetObject on <bucket>/raw/* only), env DB_HOST/DB_PORT/DB_NAME/DB_USER/DB_PASSWORD (password from the user's DPAPI file),
       log groups pre-created with 7-day retention, S3 ObjectCreated trigger on prefix raw/ suffix .json. db_admin tested locally (142 tests pass with local PG). Batch 4 DONE and VERIFIED (user-reported 2026-12-04): IAM role `telemetry-lambda-role` exists; only managed policy AWSLambdaVPCAccessExecutionRole attached; inline `read-raw-telemetry` allows only s3:GetObject on <bucket>/raw/*; trust = lambda.amazonaws.com only. `$DBHOST` check = True.
       Delete path for trigger/Lambdas/log groups/role: `infra/manual/97_delete_lambda_stack.ps1` (NOT VERIFIED; needs user confirmation).
       Trade-off to document in docs/design.md: DB password in Lambda env vars (visible to anyone with Lambda read access) instead of Secrets Manager (monthly fee + needs paid endpoints/NAT from the VPC).
     - PAUSE / RESUME (user asked 2026-12-04 10:20 IST whether they can resume and whether cost continues): resuming is safe (state file + AWS resources persist; PowerShell variables are lost when a window closes -
       reload $REGION, $BUCKET=$env:S3_BUCKET_NAME, $DBPASS from the DPAPI file, $DBHOST from describe-db-instances). While `telemetry-db` exists it costs ~$0.69/day (running) or ~$0.09/day (stopped: storage only; AWS auto-restarts a stopped
       instance after 7 days). Options offered: keep running / `aws rds stop-db-instance` (reversible; `start-db-instance` + `aws rds wait db-instance-available`) / delete (needs explicit confirmation). USER CHOSE (2026-12-04 10:23 IST local): TEMPORARY STOP so they can resume later. Stop command given; status `stopped` NOT YET CONFIRMED by the user. Stopped cost ~$0.09/day (storage). AWS auto-restarts a stopped instance after 7 days: resume or delete by 2026-12-10 at the latest (if stopped ~2026-12-04 10:25 IST).
       UPDATE 14:15 IST (user-reported): the user STARTED the database again (so it is running/billing ~$0.69/day again); `available` CONFIRMED (user-reported 14:21 IST). Batch 4 confirmed done. Now on Batch 5 (5a reload vars + check DB available, 5b log groups, 5c create db-admin function, 5d invoke init).
       RESUME: reload variables, `aws rds start-db-instance ...`, `aws rds wait db-instance-available ...`. NEXT BATCH (Batch 5): pre-create log groups /aws/lambda/telemetry-db-admin and /aws/lambda/telemetry-etl with 7-day retention, create `telemetry-db-admin` (arm64, python3.13, VPC, env vars), invoke {"action":"init"}, then ETL function + S3 trigger + test upload + `status` invoke (the Lambda-to-RDS write test), then ask before deleting.
     - Planned integration flow: db-init Lambda (same zip, handler migrate) applies schema.sql + connectivity check -> ETL Lambda S3 trigger -> test object in raw/ -> verify rows via a read-only check Lambda/CLI -> then ask to delete. Two-stage confirmation: (a) free networking pieces first, (b) separate explicit confirmation immediately before create-db-instance.
   - Next: present the RDS/network plan (SGs, DB subnet group, RDS, db-init Lambda) with cost + delete commands; get explicit user confirmation; need the list of 16.x versions
     (`aws rds describe-db-engine-versions --engine postgres --query "DBEngineVersions[?starts_with(EngineVersion,'16.')].EngineVersion"`) because local tests ran on PostgreSQL 16.
   - Lambda package: `python infra/build_lambda.py` -> `build/lambda.zip` (2.8 MB; python3.13, arm64, psycopg2-binary 2.9.10; handler `lambda_function.lambda_handler`;
     boto3 from the runtime). IMPLEMENTED; handler import from the zip tested locally; NOT deployed. Runtime/arch must be confirmed with the user at Lambda creation.
     The zip is NOT yet sent to the user (send when the Lambda step starts). `build/` is gitignored.
   Planned design: RDS PostgreSQL (private, smallest eligible instance, single-AZ, small storage),
   Lambda (in VPC to reach private RDS; avoid NAT Gateway; S3 gateway endpoint is free), IAM roles least-privilege, CloudWatch log retention.
   Present Free Plan eligibility/cost per resource and get explicit confirmation each time.
3. Local, no AWS needed: README.md, docs/design.md, architecture.md, troubleshooting.md, draft deployment.md, Lambda packaging script.

## Repository
Branch: `main` (local only; no GitHub remote configured). 21 commits at time of writing.

## Files Created
- Root: .gitignore, .env.example, pytest.ini, PROJECT_STATE.md, CHANGELOG.md
- generator/: generator.py, s3_uploader.py, requirements.txt, README.md
- etl/: config.py, validator.py, transformer.py, alerts.py, db.py, lambda_function.py, schema.sql, requirements.txt, README.md
- api/: app.py, database.py, models.py, schemas.py, requirements.txt, README.md
- api/app.py has optional API-key auth (env `API_KEY`, header `X-API-Key`; off when unset; /health open). IMPLEMENTED + TESTED locally; not yet DEPLOYED.
- tests/: test_generator.py, test_transformer.py, test_lambda.py, test_db_integration.py, test_api.py
- Empty dirs: infra/, docs/

## Files Modified
- none outstanding (all committed)

## Tests
Command (no DB; integration tests skip):
`python3 -m pytest -q`
Result: 126 passed, 26 skipped.

Command (real local PostgreSQL):
`TEST_DB_HOST=127.0.0.1 TEST_DB_PORT=54329 TEST_DB_NAME=telemetry_test TEST_DB_USER=postgres python3 -m pytest -q`
Result: 152 passed.
All required test cases from the spec are covered (valid telemetry, invalid speed, invalid GPS, RPM outlier, fuel/battery normalization, alert generation, Lambda event parsing, API health, API vehicle endpoint, API 404).

## AWS Resources
- S3: raw telemetry bucket in ap-southeast-2 - VERIFIED (user-reported outputs, 2026-11-09): Block Public Access all 4 true; SSE-S3 (AES256) default encryption;
  versioning Enabled; lifecycle rules abort-incomplete-multipart, expire-raw-90d, expire-noncurrent-versions-30d, remove-expired-delete-markers all Enabled;
  location ap-southeast-2. Bucket name (non-secret) is in the user's `S3_BUCKET_NAME` user env var; the user has not pasted it here yet.
  Bucket name (user-pasted, non-secret): `vehicle-telemetry-raw-<suffix>`. One test object uploaded: `raw/2026/12/04/telemetry_033127.json` (1338 bytes; AES256; versioned; anonymous GET = 403).
  No event notification configured yet (Lambda not created). Test object will expire via lifecycle after 90 days or is removed by the cleanup script.
- Lambda: `telemetry-db-admin` CREATED and Active (user-reported 2026-12-04 ~14:21 IST): python3.13, arm64, handler db_admin.handler, 60 s timeout, 256 MB, VPC with 3 subnets + SG telemetry-lambda-sg, role telemetry-lambda-role,
  env DB_* (password from the user's DPAPI file; stored only in the function config). Schema APPLIED and VERIFIED (user-reported 2026-12-04 ~14:29 IST): invoke {"action":"init"} and {"action":"status"} returned Status 200, no FunctionError; PostgreSQL 16.16 on aarch64; db telemetry, user telemetry_admin;
  row_counts vehicles=5, telemetry_readings=0, alerts=0. => LAMBDA-TO-PRIVATE-RDS CONNECTIVITY VERIFIED (VPC Lambda -> RDS on 5432 via SG rule). `telemetry-etl` CREATED + Active (user-reported ~14:33 IST): python3.13, arm64, handler lambda_function.lambda_handler, 3 subnets, same env/role/SG as db-admin.
  S3 TRIGGER CONFIGURED and VERIFIED (config only): id raw-json-to-etl, s3:ObjectCreated:*, Prefix raw/ + Suffix .json (lambda:InvokeFunction permission limited to the bucket ARN + source account).
  END-TO-END WRITE TEST VERIFIED (user-reported 2026-12-04 ~14:38 IST local): uploading `raw/2026/12/04/telemetry_090422.json` (5 readings, anomaly-rate 0.6) fired `telemetry-etl` via the S3 trigger.
  Log: Summary total=5 accepted=4 rejected=1 inserted=4 duplicates=0 alerts=2; REPORT duration 3427 ms (cold start incl. S3+DB), 104 MB of 256 MB used. db-admin `status` then showed telemetry_readings=4, alerts=2
  (HIGH_RPM/CRITICAL x1, INVALID_GPS/WARNING x1), latest_reading_at 2026-12-04T09:04:22Z. CROSS-CHECKED: the repo's local ETL run on the same 5 pasted readings predicts exactly this (3 batteries clamped to 100, VH003 rejected INVALID_GPS, VH005 rpm 14192 -> HIGH_RPM CRITICAL).
  => S3 event -> Lambda -> validate/transform/outlier/alerts -> private RDS write: VERIFIED. (Earlier test object telemetry_033127.json predates the trigger and was never processed.)
  REDELIVERY / IDEMPOTENCY TEST VERIFIED (user-reported 2026-12-04, unfiltered log tail + list-object-versions): re-uploading the same key created a 2nd S3 version and fired a 2nd invocation at 09:21:32Z;
  log shows `Duplicate reading skipped` for VH001/VH002/VH004/VH005 and Summary total=5 accepted=4 rejected=1 inserted=0 duplicates=4 alerts=0 (the rejected INVALID_GPS alert was NOT repeated); db status stayed readings=4, alerts=2.
  (The earlier `--filter-pattern "Summary" --since 2m` tail returned nothing, cause not established - likely log delivery timing; the unfiltered tail showed the run. Use unfiltered tails for verification.) Then session end: ask the user whether to stop or delete the DB (condition 7).
  (older note) NOT YET VERIFIED: that an upload actually fires the Lambda and writes rows. NEXT: Batch 7 = generate batch (anomaly-rate 0.6) -> upload -> tail logs -> db-admin status -> cross-check expected counts with the repo ETL on the pasted JSON; then redelivery test (re-upload same file, expect duplicates=accepted, inserted=0).
- CloudWatch: log groups /aws/lambda/telemetry-db-admin and /aws/lambda/telemetry-etl created with 7-day retention (VERIFIED, user-reported).
- RDS: `telemetry-db` CREATED 2026-12-04 ~09:41 IST (local time) via user-run `create-db-instance`. Create response (user-reported): Status `creating`, db.t4g.micro, PostgreSQL 16.16, Public=false,
  Encrypted=true, 20 GB gp3, MultiAZ=false. VERIFIED `available` (user-reported 2026-12-04): InstanceCreateTime 2026-12-04T04:14:46Z (09:44 IST), AZ ap-southeast-2c, Public=false, Encrypted=true, 20 GB gp3, MultiAZ=false, backup 1 day, DeletionProtection=false,
  PerfInsights=false, EnhancedMonitoring=0, db `telemetry`, user `telemetry_admin`, subnet group telemetry-db-subnets. Free Plan accepted this instance class (creation was not refused). Endpoint hostname not recorded; user keeps it in local var $DBHOST (their `-like` check output was not reported).
  METER RUNNING: ~$0.69/day (db.t4g.micro $0.025/hr + gp3 $0.138/GB-mo). Condition: keep it only for the integration-testing session; proposed latest deletion 2026-12-07 unless the user says otherwise.
  CLEANUP (needs the user's EXPLICIT confirmation first - condition 7): `aws rds delete-db-instance --db-instance-identifier telemetry-db --skip-final-snapshot --delete-automated-backups --region ap-southeast-2`
  then wait: `aws rds wait db-instance-deleted --db-instance-identifier telemetry-db --region ap-southeast-2`; then delete the Lambdas, then `infra/manual/98_delete_network.ps1`.
  Master user `telemetry_admin`, db `telemetry`; password only in the user's DPAPI file (never stored here).
- EC2: none
- IAM: none created
- Budgets (user-created, free): `telemetry-monthly-guardrail` ($10/month, gross usage before credits; alerts 50% actual, 100% actual, 100% forecast) - VERIFIED via user-reported `aws budgets describe-budgets`.
  Also present: `VehicleTelemetry-Budget` ($1.0 USD) - created by the user earlier (not by me); its alert settings are unknown.
- VPC: none

## AWS Deployment Status
Nothing deployed or created. No AWS resources exist.
- AWS CLI: aws-cli 2.39.6 on Windows 11 - VERIFIED (user-reported output, 2026-11-09).
- Identity check (`aws sts get-caller-identity`): VERIFIED (user-reported). Caller is an ASSUMED ROLE, not root:
  `assumed-role/AccountFullAccessRole/<session>`, account ID masked here as `...4923` (user masked it; keep masked in the repo).
  Note: this role is broad (full account access) - fine for the user's setup work; project roles (Lambda/EC2) must still be least privilege.
- Region: **ap-southeast-2 (Sydney)** - VERIFIED as the CLI's configured region (user-reported `aws configure get region`).
  The user decided on 2026-11-09 to use ap-southeast-2 because they believe their Free Tier account cannot use ap-south-1.
  (Unconfirmed: AWS Free Plan itself does not normally restrict regions; a restriction would more likely come from the role/organization policy.
  An optional read-only check was offered; not required.) Always pass `--region ap-southeast-2` explicitly in commands.
  Note: S3 `create-bucket` outside us-east-1 needs `--create-bucket-configuration LocationConstraint=ap-southeast-2`.
- Free Plan / credit status (user-reported, 2026-11-09): plan = Free; credit balance = $120; credits expire <expiry date>.
  Under the Free Plan nothing is charged unless the user upgrades (per AWS); when credits or 6 months end, AWS emails upgrade instructions.
  Still require per-resource explanation + confirmation before creating anything.

## AWS Access & Billing Policy (user decisions, 2026-11-09)
- Access: the USER runs all AWS CLI commands on their own Windows machine and returns only non-sensitive output.
  I must NEVER request, store or handle access keys, secret keys, passwords, MFA codes or other secrets. Prefer `aws login` or
  IAM Identity Center (short-lived credentials); do not use `aws configure` with long-lived access keys. Commands must be PowerShell-compatible.
- Region: `ap-southeast-2` (Sydney) is the project region (changed from the original ap-south-1 by the user's decision on 2026-11-09). Do NOT change it again without telling the user first.
- Billing: approval to use AWS services is NOT blanket approval for billable resources. Before creating EC2, RDS, CloudWatch logs,
  Glue, NAT Gateway or anything potentially chargeable I must: check the user's Free Plan/credit status, explain what/why, give expected
  cost or free-plan coverage, give cleanup/deletion commands, use the smallest suitable config, avoid NAT Gateway and unnecessary public IPs,
  keep RDS private where practical, set CloudWatch log retention, and get explicit user confirmation first.
- Do not create infrastructure just because an AWS onboarding wizard recommends it.
- Free Plan facts (AWS blog, retrieved 2026-11-09): accounts created on/after 2025-07-15 get $100 credit (+ up to $100 earnable), Free Plan lasts
  6 months or until credits run out; user's plan type/credit balance is NOT yet known - must be checked in Billing > Credits before any billable step.

## Environment Variables
See `.env.example`. Test-only: TEST_DB_HOST, TEST_DB_PORT, TEST_DB_NAME, TEST_DB_USER, TEST_DB_PASSWORD.
Optional: TH_<THRESHOLD_NAME> overrides (see etl/config.py), LOG_LEVEL, DB_CONNECT_TIMEOUT.
AWS_REGION=ap-southeast-2 (user's decision, 2026-11-09).

## Local dev database (throwaway, NOT an AWS resource)
PostgreSQL 16 cluster at `/var/lib/postgresql/devpg-telemetry`, port 54329, listens on 127.0.0.1, trust auth, DB `telemetry_test`
(schema applied). Created because the `postgres` OS user cannot read the scratchpad path.
```
# start
su postgres -c "/usr/lib/postgresql/16/bin/pg_ctl -D /var/lib/postgresql/devpg-telemetry -o '-p 54329 -k /var/lib/postgresql/devpg-telemetry -c listen_addresses=127.0.0.1' -l /var/lib/postgresql/devpg-telemetry/log.txt -w start"
# stop
su postgres -c "/usr/lib/postgresql/16/bin/pg_ctl -D /var/lib/postgresql/devpg-telemetry stop"
# (re)apply schema
psql -h 127.0.0.1 -p 54329 -U postgres -d telemetry_test -f etl/schema.sql
```
If the environment was reset, re-create with `initdb` as above. Integration tests TRUNCATE tables — only use on this test DB.

## Known Problems / Notes
- API has NO authentication/rate limiting. Do not expose publicly until decided (restrict security group or add API key).
- API opens one DB connection per request (fine for demo scale; pool if needed).
- The throwaway local DB currently contains leftover test fixture rows (tests TRUNCATE tables); it is not real data.
- The local DB was found stopped at session start (sandbox restarts do this); restart with the commands above (remove stale postmaster.pid if needed).
- `reading_id` in `alerts` is nullable by design (INVALID_GPS alerts refer to rejected records). Document in docs/design.md.
- Alerts are created per reading; a vehicle that stays in a bad state raises a new alert each reading (no alert de-bouncing yet) — possible future improvement.
- Lambda packaging: psycopg2 must be built for the Lambda runtime/arch (see etl/requirements.txt). Not yet addressed; do in Phase 6.
- Installed in this sandbox (pip, --break-system-packages): psycopg2-binary, boto3, fastapi, uvicorn, httpx, pydantic.
  A fresh environment must `pip install -r` the requirement files.
- Fixed during development: record without `eventName` was silently ignored (now InvalidEventError); redelivered S3 events duplicated
  INVALID_GPS alerts (now idempotent). Record both in docs/troubleshooting.md in Phase 11.

## Decisions
- Reject = structurally invalid or physically impossible; clamp fuel/battery >100 (logged); outliers (RPM, temp, speed) are KEPT and alerted.
- Duplicate telemetry handled by UNIQUE (vehicle_id, recorded_at) + ON CONFLICT DO NOTHING; one transaction per S3 file.
- Permanent errors logged & skipped; transient errors raised for Lambda retry.
- Unknown but well-formed vehicle IDs (^VH\d{3}$) are auto-registered in `vehicles`.
- Region unset; ask before any AWS work.

## Important Commands
```
python3 -m pytest -q
cd generator && python3 generator.py --batches 2 --seed 1 --output-dir output
```

## Cost/Safety Notes
No billable resources exist. Before Phase 5+ confirm Free Tier status and warn about RDS, EC2, public IPv4, CloudWatch logs, Secrets Manager.

## Blockers
- Free Plan/credit status unknown; per-resource billing confirmation still required before any billable resource. Local work is not blocked.

## Resume Instructions
1. Read this file.
2. Inspect the repository (`git status`, `git log --oneline`).
3. Verify the local dev DB is running (see above) and run the test commands.
4. Continue from "Next Task".
