# MOLA 2.0 DEVELOPMENT MEMORY

## Current Project Status
2026-12-15 • GitHub PR #1 from feature/mola-2.0-rebuild targets main. Owner approved merging the private pilot after successful checks. Historical offline log follows. See the final entry for current results. No deployment or live data access.
Upstream main 2273b530c8fd60f274c026e127dc8f574952c834. Local commits are transfer IDs. Cherry-picking creates new IDs.
## Completed Tasks
1. Inspected six commits, main, CI run 48796514059 (successful), Streamlit, dependencies, and 31 files. Verified downloaded blob hashes. Preserved original guide as PERSONAL.md and extended .gitignore. Legacy compile passed. Local snapshot only, no database backup. GitHub app denied branch creation (403). Owner selected bundle delivery. Next build API.

2981a845dcc44ed2722704b582f301ce81ebf985 precedes this step.
2. Added cloud/api schema.sql, Alembic env and revision, db.py, main.py, requirements and test_cloud.py. One local unittest passed (auth and CSRF). Package installation failed for SQLAlchemy. PostgreSQL pending. Next add projects and credit workflow.

e7c9240c9a2396a601bb326895dcd81ac7e28656 precedes this step.
3. Updated main.py and test_cloud.py, added storage.py. Two tests passed locally including proof validation, isolated downloads, role enforcement and duplicate approval. R2 pending. Next render jobs.

1d2b100459b98edc91a02683feb030de4924014c precedes this step.
4. Added worker.py. Updated main.py and test_cloud.py. Four tests passed, including two-scene H.264, download, duplicate enqueue, stale lease and refund. No AI motion. Next exercise budget.

d1d6f14562409443a4a0313438ff040607f210d3 precedes this step.
5. Added providers.py and extended test_cloud.py. Five tests passed locally covering timeout, duplicate suppression, hold, settlement and disabled ComfyPod. No network calls. Next web UI.

201dadca629ffdfbe2c1ef5c31942c36de9a2fb4 precedes this step.
6. Added cloud/web App Router pages, layout, style, PostCSS, TypeScript and package config. JSON parsing and node --check passed. npm install --offline failed ENOTCACHED. Build and browser pending. Next Compose and CI.

e065ab45c89aa1d37dc94efd7c539844c79e7657 precedes this step.
7. Added cloud Compose, Dockerfiles, ignores, Caddyfile, environment example, backup/restore scripts and .github/workflows/cloud.yml. Raised FastAPI floor. YAML parsed and both sh -n checks passed. No Docker binary or PostgreSQL server here. Next verify concurrency and document rollout.

a28ee0c35f19661b8961ca615c915dab62ef0f8c precedes this step.
8. Updated test_cloud.py and cloud.yml. Eight unittest cases passed with temporary SQLite and local FFmpeg. Fifteen simultaneous holds on ten credits accepted exactly ten. Bad password, isolation and suspension passed. Starlette warned about deprecated httpx TestClient support. Next operator guides.

9114a36d61323ec2096110af299ef0a6160f7b50 precedes this step.
9. Added cloud/costs.py. Synthetic arithmetic assertions passed for monthly cost, affordable volume and payer break-even. No supplier quote or revenue observed. Next package documentation.

## Documentation
10. Wrote Burmese README and eight English guides. Checked README links and git diff whitespace. Prior local commit d0819fd8242ee1aa9a8f07f38599167bd7bfc00b. The last commit containing this file can be found with git log -1 -- memory.md.
## First transfer rehearsal
11. Verified transfer through 4225199ca1b86fbb51b69e896b900d9d189a1f42 with git bundle verify and cherry-picked the range onto a fresh snapshot of the 31 upstream files. No tree differences. All eight tests passed again after import. This check updates memory.md only. Remote push and Cloud pilot CI remain pending.
## Second development pass
6fe0112d9a6e5a19bb550acfb42f2ab148b5c411 precedes this step.
12. Updated cloud/api/{main,storage,worker,test_cloud}.py, Dockerfile, Caddyfile and cloud CI. Two targeted tests passed for WAV validation, access control, mixed AAC export and invalid captions. Visually checked a temporary Myanmar frame. No paid traffic. Next wire web controls.

9e588b002156889daf0d81414810250b51768d23 precedes this step.
13. Added cloud/web/app/story.ts and story.test.mjs. Updated web Dockerfile and page.tsx. Three Node tests passed. Babel transformed the TSX and story helper. Next build and browser unverified. Next account recovery.

a5bb2d2fcc77cf3eb79740d3ecc901b5d2dcd839 precedes this step.
14. Added migration 002 and updated main.py, test_cloud.py and page.tsx. SQLite recovery test and Babel transforms passed. Existing customers can rotate via Settings. PostgreSQL pending. Next test stack in CI.

8fd76165b2814f60e86bf8278217f96b49d2f28f precedes this step.
15. Added cloud/smoke.py and updated .github/workflows/cloud.yml for Caddy HTTPS, Chromium, registration, project persistence, logout and isolated restore. YAML, bash -n, compileall and all 11 SQLite tests passed. CI itself has not executed. Next revise guides and rehearse transfer.

## Offline handoff
16. After c2ea1ed0b45f08ba881cc7d11ba7373b80ccd39e, updated README.md, docs/user-guide.md, docs/security.md, docs/database.md, reasons.md and this log. Reviewed guide links and transfer instructions. Branch feature/mola-2.0-rebuild, still local. Use git log -1 -- memory.md to resolve the containing transfer commit.
## Files Created
PERSONAL.md, memory.md, reasons.md, cloud/api, cloud/web, cloud infrastructure, cloud/costs.py, cloud.yml and docs/{architecture,database,security,deployment,ai-providers,cost-model,user-guide,troubleshooting}.md.
## Files Modified
Root README.md and .gitignore. Personal runtime files unchanged.
## Tests Executed
Legacy compile, API unittest suite, local FFmpeg and FFprobe, cost assertions, config parsing, shell syntax and README file links.
## Test Results
Unit tested and locally integration tested using SQLite, test accounts and filesystem. The latest run passed 11 backend tests and 3 Node helper tests. The earlier eight-test result is historical. No production verification. PostgreSQL, Docker, browser, R2, provider integration, audits, restore and new CI unverified.
## Architecture Decisions
See reasons.md for constraints and tradeoffs by step.
## Known Problems
Original offline handoff superseded by the GitHub log below. No live secrets or paid transport. No package lock generated. Setup uses one pilot plan and still-image scenes with optional sound and captions.
## Security Considerations
Use test data only. Resolve the launch gates in docs/security.md. Do not expose the pilot publicly.
## Remaining Tasks
Phases 1–7 partial pending target stack validation, email verification and assisted recovery, complete UI, editable resources, subscriptions and plan administration. Phases 8–9 adapters only. Phase 10 supports local stills with ordered scenes, WAV mix and caption overlays. AI motion and advanced timeline editing remain outstanding. Phase 11 R2 testing, signed uploads and deletion pending. Phase 12 expand admin screens, notifications and reconciliation. Phases 13–15 CI, hardening, recovery, approved beta and load tests pending.
## Next Action
See the latest GitHub entry below. Earlier step IDs refer to the local rehearsal.

## GitHub delivery • 2026-12-15
17. v2/cloud-core starts from main 2273b530c8fd60f274c026e127dc8f574952c834. Confirmed the existing rebuild branch shares that base. Imported the API, migrations, worker and tests under cloud/api, PERSONAL.md, .gitignore and these two logs from local 12ef175. Re-ran python -m unittest -q (11 passed on SQLite with FFmpeg) and Node story helpers (3 passed). Docker and PostgreSQL unavailable locally. Next publish the web client and operator files.

18. v2/studio builds on 8e95076b8fe87d111c41cc1dd463d86514724e06. Confirmed 18 intended core paths on GitHub with no deletions. Added cloud/web, Compose, Caddy, backup and restore scripts, smoke.py, costs.py, environment template, docs and Burmese README. Python compile, YAML parsing, both shell syntax checks and three Node helper tests passed. Next test publishing workflow permissions. Browser and container execution pending.

19. feature/mola-2.0-rebuild integration based on v2/studio c5c5d7858308990b74e7d177e27d9edba7db618e. Verified 44 cumulative files against main. Prepared .github/workflows/cloud.yml for PostgreSQL migrations, Docker, HTTPS browser and restore checks. YAML parsed locally. Check remote execution next.

20. v2/scene-timing follows integration 0ebce7a45836a7bb1cbc8f537805e9589b0821f9. Changed API main.py, worker.py, test_cloud.py, web app/page.tsx, story.ts, story.test.mjs, README and user guide. Bound timing and captions to each scene. All 11 backend tests passed including unequal lengths with mixed audio, rejected invalid durations and the legacy payload. Four Node tests passed. Playwright Babel transformed TSX and TS. No workflow runs returned for the integration SHA. Next add invoice review.

21. v2/invoice-review follows 8cc0d23f6bd8e64d1dfacdbe6a0363a58634c1b0. Updated cloud/api/{main,providers,test_cloud}.py, web app/page.tsx, README and docs/ai-providers.md. Admin can settle confirmed costs and view usage. 13 backend tests passed locally, including 16 concurrent requests, unauthorized and duplicate settlement, overrun recording and audit. Babel transforms passed. No billable calls. Next integrate and verify the PR diff.

## Operations and QA
22. v2/maintenance follows 10a74ab3dbca7a0d3b620bad76c1da8f41fdb3a1, integrated through a fast-forward on feature/mola-2.0-rebuild. Opened draft PR #1. Confirmed the 45-path diff and exact Git tree match at that revision. Original CI run 49565429272 passed. Cloud run 49565429380 was still installing packages at last inspection.

Added cloud/api/maintenance.py and cloud/systemd/mola-backup.{timer,service}. Updated cloud/compose.yaml, cloud/api/test_cloud.py, docs/deployment.md, README and these logs. The new worker expires stale sessions and checks ledger totals hourly. The optional timer is not installed. Local unittest passed 14/14. Compose YAML parsed. Calendar and unit syntax passed with recursive dependency checks excluded. Full systemd verification could not resolve docker.service here. Next verify latest GitHub Actions, including PostgreSQL, the browser and isolated restore. No production verification.

23. v2/account-load follows cf66c63aa01c4475d2e68187e7829a500b20d5f9. At that SHA the Personal CI and PostgreSQL test step passed, Docker verification was pending. Local full-length test issued 15 duplicate submissions, observed one hold, and downloaded a 180-second 1280×720 H.264 file with 4,320 frames. Temporary files removed. First SQLite isolation rehearsal passed 10 accounts then hit a lock during growth to 100. Updated cloud/api/main.py and test_cloud.py and added rehearse.py. Rerun passed all 15 tests and 10/100 customer isolation with ten worker threads. Updated README and cloud.yml to avoid redundant push and PR runs. Next inspect PR checks and await owner approval. This is an in-process rehearsal, not a capacity guarantee.

24. v2/browser-check follows dcd92627b4c4849826a9e5fa5d548eb08ae04124. Run 49565858310 on cf66c63 passed Ruff and 14 tests each in SQLite and PostgreSQL, built the containers and reached authenticated project creation. Browser lookup failed on the exact wrapping label, so restore was skipped. Changed cloud/web/app/page.tsx and cloud/smoke.py to name the project control explicitly, check its role and verify persistence after reload. Python compile and Babel transforms passed. Await new Actions result.


## Latest Task
25. On feature/mola-2.0-rebuild, verified 220afcc6f328e3d1d2640778d6f6e18c6d6a6fe2 against the exact local Git tree. PR #1 contains eight implementation commits and 49 changed paths with no deleted files. This documentation update changes memory.md and reasons.md only. Use git log -1 -- memory.md for its containing SHA and PR #1 for the final merge SHA.

- Implemented for private testing. Personal Edition remains available. No live data migration.
- Unit tested. Four Node helper tests passed. GitHub CI 49566640973 passed.
- Integration tested. Cloud run 49566641046 passed Ruff, 15 SQLite tests, PostgreSQL migrations and 15 PostgreSQL tests, Docker Compose build, HTTPS browser registration, login, project persistence after reload, sign-out, backup and isolated restore. This supersedes earlier pending and failed results.
- Production verified. No. Real fal generation, authorized RunPod and ComfyUI processing, R2 permissions, billing, full security and operational readiness remain unverified. Multi-plan subscriptions, provider-to-render orchestration and the complete set of customer and admin pages remain incomplete.

Next action after the owner-approved pilot merge is to validate private staging storage, review dependencies and complete offline provider orchestration before requesting any paid integration run. Check PR #1 for the final checks on the documentation revision. No deployment authorized.

26. v2/media-retention from main 9b0eb39783a98ddba9852a1de5e08ff3ecc425d4. Added cloud/api/retention.py. Updated main.py, storage.py, test_cloud.py, cloud/compose.yaml, cloud/web/app/page.tsx, README, docs/deployment.md and both root logs. Local SQLite suite passed 17 tests including the cutoff, audio preservation, payment history, repeated cleanup and simulated R2 failure recovery. Babel transformed the page. No live objects accessed. Next review the impact on existing photos including proofs before merge and deployment. See the PR for the containing SHA and CI.

27. 2026-12-16 • v2/telegram-manual from PR #2 at 48d8c0f14b534feab0a2ed6539d7b9a740734852. Added cloud/api/manual.sql and versions/003.py. Updated main.py, test_cloud.py, cloud/web/app/page.tsx and style.css, cloud/smoke.py, README, docs/database.md, docs/user-guide.md and these logs. Wallet links to the supplied Telegram handle. Operators record confirmed transactions manually. Closed new proof submissions while preserving earlier records. Local unittest passed 18/18, Python compile and Babel transform passed. See the PR for commit ID and CI. Verify contact ownership before launch. No live payment, deployment or Telegram messaging. Pricing and subscription activation remain separate.

28. 2026-12-16 • v2/r2-staging-check from main 959266c9edace0606c49633d8226bf64b218edb8. Added .github/workflows/r2-check.yml and cloud/api/{r2_check,test_r2_check}.py. Updated README and both root logs. Parsed the YAML and checked manual dispatch, job environment and step environment. Local unittest passed 24/24 including six mock probe cases. No live credentials were read or R2 operations performed. See the PR for the commit SHA and CI. Next merge after approval and manually run R2 staging check on main. A passing probe covers object operations only. Deployment and private download checks remain separate.

29. 2026-12-16 • v2/r2-diagnostics from ec0a6e243269f94d733f96791cf183d7ee111b91. Run 49722603341 first rejected the endpoint. Job 153173015374 passed configuration checks but the write was unconfirmed. Read and cleanup never ran. Updated cloud/api/r2_check.py, test_r2_check.py, README and root logs. All 27 local tests passed, including redaction and simultaneous failures. No further live probe attempted. Next merge after approval and start a fresh dispatch from main. Verify any leftover staging object before removing it.

30. 2026-12-16 • v2/r2-request-check from b2bd191396a2dfda96ab082abf63a9724c05bc0f. Job 153179441974 again returned InvalidArgument. No credential fault was confirmed. Changed cloud/api/{storage,r2_check,test_r2_check}.py, README, memory and reasons. Added standard dashboard credential checks, a signed random-prefix list, fixed error categories and explicit client configuration. Local unittest ran 31 tests, 30 passed and one SDK test skipped because boto3 is absent locally. CI installs boto3. Next review PR results and dispatch the updated main workflow after approval. No live data accessed by this change.

31. 2026-12-16 • v2/neon-staging from 8f5d8c0c538e5302bf1ba7d003888a3f8fa592a2. Confirmed R2 job 153195136428 passed the live temporary write, read and cleanup. Added .github/workflows/neon-check.yml, cloud/api/neon_check.py and test_neon_check.py. Updated README, docs/database.md, memory and reasons. Parsed workflow YAML. Local suite passed 34 with two skips. Re-ran four local probe tests after simplifying TLS enforcement. Disposable PostgreSQL and real SDK tests run in CI. Check the PR for its commit and CI. Next connect the dedicated staging project and verify the manual check after approval. No Neon connection, schema changes or deployment yet.

32. 2026-12-16 • v2/neon-initialization-log. With owner approval, confirmed that mola-staging was a non-default child of production and that neondb had no public tables. Applied the SQL for revisions 001–003 from main at 8f5d8c0c538e5302bf1ba7d003888a3f8fa592a2 through the Neon connector in one transaction, including the Alembic version table and revision 003. Verified 16 application tables with zero rows, users.recovery_hash, indexes expiry, ready and manual_customer, and four enabled history triggers. Updated README, memory and reasons. No production changes, deployment or GitHub Actions connection test. PR #7 remains open for review.

33. 2026-12-16 • Verified that #7 added the manual Neon check to main at 49e692a9485026d24d9d1adcd7b7719f49c795d6. The later merge of #8 into v2/neon-staging left step 32 outside main. Copied the three documentation updates to v2/neon-docs-main for review against main. No workflow run was listed for that commit at verification time.

34. 2026-12-16 • Inspected Neon staging check run 49737508674, job 153218059926. Checkout, Python setup and client tests passed. GitHub supplied a masked secret. The URL validator rejected its format before opening a database connection. Added Burmese troubleshooting steps. Awaiting a corrected staging URL and a new check.

35. 2026-12-16 • Retried run 49737508674 after the owner updated the secret. Job 153221646233 again stopped at URL validation before connecting. Confirmed the staging compute hostname matches the expected pattern using dummy credentials. Opened #10 to handle quoted copies and report specific format problems. Six offline tests passed, one disposable database test skipped locally. Next run a fresh Neon staging check from main after #10 merges. No live connection was established by this retry.

36. 2026-12-16 • Confirmed #9 and #10 reached main. Inspected Neon staging check run 49739752004, job 153225424035 at 51cea40. The validator detected a pooled endpoint before connecting. Documented how to replace the staging environment secret and retry. No database changes. Live verification remains pending.

37. 2026-12-16 • Retried run 49739752004 after the owner reported saving the update. Job 153230697478 still detected a pooled hostname before any database connection. Verified the staging compute's direct hostname via Neon metadata. The stored secret could not be inspected. A direct URL in the mola-staging environment still needs verification.

38. 2026-12-16 • Retried run 49739752004. Job 153234125928 rejected a pooled hostname before authentication. Opened #12 to accept either URL form only for the verified staging compute and neondb. Eight offline tests passed and one disposable PostgreSQL test was skipped locally. Tested both real host formats offline with dummy credentials. After merge, start a new manual run on main. No database writes or deployment.

39. 2026-12-16 • Run 49743325196 on main passed URL validation. Jobs 153236936525 and 153238331540 failed with a generic database error. A separate read through Neon confirmed neondb revision 003 and 17 public tables. Added fixed diagnostic messages for the driver, login, network, TLS and read-only verification. Prefer the runner's default CA file when available. Eleven offline tests passed and one disposable database test was skipped locally. The cause is still unknown. A new manual run after merge is needed.

40. 2026-12-16 • Verified [Neon staging check run 49744754657](https://github.com/naungnaung95/MOLA-Personal-AI-Studio/actions/runs/49744754657) on main at 5370213487756c0f457cf67eb5a748166c3b5046. Job 153241586996 passed all steps. The encrypted read-only query succeeded and the migration table was detected. Updated the Burmese README and English work and decision logs. No database writes, migrations or deployment were performed by this check.

41. 2026-12-16 • Prepared Cloudflare Tunnel and Access staging for the owner's Docker host from e4cc986c710389521c8ea14dc56a046045092957. Added a separate Compose project, Access token gate, Caddy routing, pinned Neon launcher, read-only Neon and R2 preflight, explicit jobs and publish profiles, host checks and deployment guide. Added CI rehearsal using dummy settings. Three offline tests passed locally including signed JWT rejection cases. The SQLAlchemy round trip and Docker rehearsal require CI. No tunnel, host, DNS, credential, migration or production changes were made.

42. 2026-12-16 • Exercised the Access gate on a loopback HTTP server using a generated RSA key. Valid signed requests with a query string passed. Unsigned requests, duplicate assertion headers and wrong paths returned 403. Rechecked environment and preflight guards locally.

43. 2026-12-16 • Investigated the Codespaces registration 403 on main a9ab73f. Added a narrow origin check for the forwarded 8080 preview and regression tests for registration, login and rejected requests. Updated the Burmese README. All 19 test_cloud tests passed locally with temporary SQLite. Live Codespaces headers and PostgreSQL registration remain unverified.

44. 2026-12-16 • Confirmed PR #16 merged with passing CI. The user still saw a generic registration error. Added a guarded localhost Host case and safe UI error categories. Local tests passed (20 SQLite backend and 5 Node tests). Actual forwarded headers, deployed version and live registration remain unverified.

45. 2026-12-16 • Investigated a sign-in failure after PR #17. Added sign-in, session and dashboard errors, email trimming, autofill hints and a browser retry test. Six Node tests and three SQLite authentication tests passed locally. The live preview response and installed commit are unknown. No user credentials or live data accessed.

46. 2026-12-16 • Added a password visibility control to login, registration, reset and Settings. Added browser checks for click and keyboard toggles, value preservation, submission and recovery-code masking. Updated Burmese instructions. Local TSX transformation, Python compilation and six Node tests passed. The running Codespace needs a frontend rebuild.


47. 2026-12-17 • Replaced the Storyboard image dropdown with a visual thumbnail picker, added Library thumbnails, per-scene previews and a selected character portrait preview. Added an authenticated inline-only image preview route for local and R2 storage while retaining attachment downloads. Extended API tests and the HTTPS browser smoke test with a disposable image. Updated the Burmese README, English user guide and engineering decision log. PR #18 remains the review target; CI and live Codespaces verification are pending. No account data, credits, production media or deployment settings changed.


48. 2026-12-17 • Added inline MP4 playback to the Library using native video controls, a separate download link and responsive card styling. Extended the authenticated preview endpoint to serve only image/jpeg and video/mp4 inline, with explicit MIME overrides for local files and signed R2 URLs. Added rendered-video, ownership and remote-signing tests. Updated Burmese README, English user guide and engineering decision log. PR #18 remains open; CI is running. No deployment, account, credit or production media changes.


50. 2026-12-17 • Added permanent Delete photo and Delete video actions to Library cards with a confirmation step. Added an authenticated owner-scoped DELETE endpoint and local/R2 storage deletion. Kept zero-size asset metadata for foreign-key history, blocked deletion of payment proofs and photos used by queued/running exports, and recorded an audit event. Deleted items disappear from the Library and any unsent scene/portrait selection. Added API and browser tests and updated the Burmese README, English user guide and decision log. Branch feature/delete-library-media; no deployment or production media changes.

51. 2026-12-17 • Integrated landscape/portrait export ratio on top of the latest main branch, preserving Library photo/video deletion from PR #20. Added validated 16:9/9:16 Story input, 1280×720 and 720×1280 rendering, FFprobe dimension assertions, API validation/default tests and browser selector coverage. Updated Burmese README, English user guide and engineering decision log. No deployment, production data, credits or media changes.

## Admin Free Generation Mode

The backend grants the optional MOLA_ADMIN_FREE waiver to admins at queue time. The Studio and Wallet display the waiver. KIE and fal activation, estimates and provider holds remain separate.

## Wan 2.2 5B
Added the optional WaveSpeed admin model to Studio. The dedicated worker checks the USD balance, reserves five cents, submits one signed image and prompt, polls the prediction and stores validated MP4 output in the Library. WaveSpeed is disabled by default. The existing KIE trial and Wan 2.6 keep their original queue.

2026-12-18 • Added the admin AI Video workspace, an original dusk illustration, responsive styling, inline project and image creation, charge confirmation, progress and playback. The private Codespaces launcher keeps the existing mola-preview service names, checks revision 004 and offers explicit KIE and WaveSpeed worker profiles. Added browser coverage with mocked routes. No production deployment or paid generation.
