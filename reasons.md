# MOLA engineering decisions

## 1. Preserve the Personal Edition
The existing Streamlit app reads local SQLite files and contacts ComfyUI directly. Running it as a multi-user service could mix customer data. The cloud code has a separate build context, database and storage. The existing root commands remain available. A snapshot tag lets the owner apply only the change commits to real GitHub history.

## Add cloud schema and cookie authentication
Argon2id uses a fresh salt for each account. Only session digests enter the database. The browser must use HTTPS and send the expected origin and custom header. A single transaction per operation lets errors roll back associated writes. SQLite is an explicit offline test fixture. PostgreSQL locks need separate verification.

## Add private images, projects and manual credit review
A server-defined demo pack prevents clients choosing a credit amount. Locking pending payments serializes reviews. Unique ledger events protect against duplicate credits. Re-encoding images removes metadata and rejects invalid input. The API mediates uploads so validation precedes storage.

## Lease storyboard jobs and validate 720p exports
A job holds one demo credit until FFprobe verifies the output. Attempt numbers fence stale workers. The renderer uses generated paths and bounded subprocess calls. A failed third attempt releases the hold. This retry policy applies only to local rendering.

## Reserve fal estimates before adapter calls
Integer cents avoid rounding. A committed hold survives a network timeout, so replay cannot silently bill twice with the same key. The provisional $2 per-request limit and $18 hold preserve headroom. No paid adapter is exposed through HTTP until model, consent, and billing tests pass.

## Connect Next.js studio and payment review to FastAPI
A same-origin API keeps cookies out of browser JavaScript. Shared screens combine related tasks for the pilot. Polling refreshes export and balance data without a persistent socket. The interface explicitly labels mock payments and static output.

## Add loopback Compose deployment and cloud CI
Publishing only loopback HTTPS keeps an unverified beta private. A migration container serializes startup. Restore checks target a fresh database. CI repeats tests on PostgreSQL because SQLite serializes writers differently.

## Exercise credit contention and session revocation
Concurrent spending needs a test separate from sequential retries. PostgreSQL tests require explicit opt-in and a dedicated test database because they truncate fixtures.

## Model pilot costs with explicit inputs
Decimal arithmetic and user-supplied prices separate current quotes from fixed policy. The model distinguishes paying users from registrations and counts total exported minutes.

## Document the pilot and transfer changes
The Burmese guide separates the tested still-image workflow from future generation. The English log records scope, failures and checks. The transfer bundle uses a snapshot tag because direct Git cloning failed TLS validation. Cherry-picking only the changes after that tag preserves actual upstream history and existing file modes. Never push the synthetic snapshot branch directly.

## Mix PCM voice and music and burn Unicode scene captions
Rebuilding PCM removes extraneous metadata and avoids accepting arbitrary codecs. All tracks must belong to the customer. Caption text goes into a temporary file. Filter options and filenames remain server-controlled. FFprobe verifies audio length against the picture.

## Add scene ordering, soundtrack controls and admin views
Scenes can repeat an image and move independently of upload time. Caption lines correspond to timeline positions. The account suspension and review controls call existing protected routes. The offline budget view reports recorded values only.

## Support single-use recovery codes and revoke sessions on reset
A 256-bit code avoids sending credentials by email during the pilot. Only the digest persists. Row locks serialize sign-in and reset. Reset revokes sessions and replaces the code. Losing both the password and code requires a separately verified support process.

## Exercise HTTPS registration and restore in cloud CI
Testing the assembled stack catches routing, cookie and TLS errors that TestClient cannot see. A disposable browser home trusts only the local test certificate authority in addition to normal roots. The restore goes into a fresh verification database.

## Keep one cumulative bundle
The feature branch was absent on GitHub. A complete range covers new imports and the first bundle tip identifies the exact upgrade boundary for existing local work. Always apply the range onto the real repository so GitHub history and legacy file modes survive.

## GitHub delivery
17. Branch from the real Personal Edition commit to preserve history. Group the API with its migrations and tests so a reviewer can run the local suite without installing the browser stack.

18. Keep the studio behind a loopback HTTPS proxy so the pilot can exercise secure cookies without making a publicly accessible service.

19. Run PostgreSQL and the browser on disposable CI runners. SQLite cannot validate PostgreSQL row locks or proxy TLS.

20. Each occurrence of a repeated image has independent timing and text. Preserve older payload serialization so retries still match stored idempotency keys. Sum the same durations for audio, video and output validation.

21. Use the same transaction for the confirmed invoice, release of the hold and audit record. A timeout gives no evidence of zero cost. Record overruns even above the estimate so later requests see actual spend.

22. Check financial totals without repairing them automatically. An incorrect automated adjustment could conceal the original discrepancy. The maintenance worker only receives the database connection. Use an optional host timer for backups to avoid giving an application container the Docker socket.

23. Holding an exclusive SQLite transaction during Argon2 verification starved unrelated requests. Bound password work to two simultaneous calls per process and release database locks during registration hashing and login verification. Recheck suspension and password under lock to prevent a concurrent password reset or suspension from issuing a stale session. Run the cloud workflow on pull requests to avoid running the same build twice.

24. A wrapping label can include the text of newly rendered options. Name the project combobox independently of its options. Reloading before the second assertion checks persistence beyond component state.

25. Keep the tested pilot isolated from Personal Edition and retain the branch history in a merge commit. The successful restore used a disposable database. It does not establish recovery of remote media or validate production infrastructure.

26. Expire images and videos by their own creation times. The API enforces the cutoff independently of the hourly storage sweep. Keep zero-byte metadata rows so financial, character and job references survive. Clear quota usage only after storage confirms removal. Retry failed deletions and leave audio untouched. Portraits and payment proof images share the image classification and therefore expire too.

27. A direct Telegram link lets customers choose what to share. The URL carries no account identifiers. Record whole MMK and credits separately because a price schedule has not been supplied. Enforce unique references, account role checks and balance limits in the database transaction. Corrections create new entries so operators can trace earlier decisions.

28. Limit the storage check to manual runs on main in the expected repository. Keep secrets scoped to the last step, validate the Cloudflare hostname and bucket, and never print provider exceptions. A random key and conditional creation prevent replacing existing objects. A failed create cannot authorize deletion. After an acknowledged write, attempt removal even on read failure and require a 404 to confirm absence. An ambiguous write can leave a test object, so the error identifies its random key for review.

29. The previous catch-all made account, permission and connectivity errors indistinguishable. Return fixed guidance for known codes and a bounded HTTP status for unknown responses. Never echo service messages, credentials or headers. Keep both read and cleanup errors visible. A write without acknowledgement cannot establish ownership for automatic deletion.

30. Separate authentication and listing from conditional upload. Scope the list to one result at the fresh random probe key, retain the overwrite guard and stop on a collision. Pin signature version and path addressing in the shared client and calculate optional checksums only when required. The offline signing test uses synthetic credentials. No remote response text is printed. Successful listing alone cannot prove write access.

31. Separate the Neon connectivity check from migrations and the application test suite. A read-only transaction tests the login without modifying an existing database. The direct endpoint avoids transaction pooling while checking the staging connection. Limit the URL options and enforce TLS verification in the client. Keep the remote URL out of test steps and suppress raw driver exceptions to avoid exposing credentials.

32. The owner approved initialization on the staging branch only. Checking the branch and rejecting a nonempty schema prevents accidentally repeating the setup. Applying the schema and Alembic revision together keeps the migration record consistent if a statement fails. Reading the catalog and counting rows verifies the setup without inserting sample payments or accounts. GitHub Actions uses separate credentials, so it still needs its own connection check.

33. A merge into a feature branch after its pull request closes does not update main. A documentation-only pull request preserves the staging record without reapplying migrations or changing the workflow.

34. The direct URL validation error occurs before authentication. Check the copied value for a pooled hostname, shell commands, quotes, whitespace or unsupported options before changing passwords. The Node runtime warning came from successful setup actions. Keep the URL out of logs and chat.

35. A second generic validation failure cannot distinguish a pooled endpoint from a formatting problem. PR #10 recognizes a single quoted URL or quoted psql example as plain text, without shell execution. Fixed diagnostic messages avoid printing credentials or raw parser errors. Keep direct-host, TLS and read-only checks. Start a new workflow after merging to test the changed code.

36. The pooled hostname explains this failure. Turning off pooling in the Neon connection dialog changes the URL offered for copying. GitHub still uses its saved value until the environment secret is updated. Use a fresh direct URL from staging to avoid accidentally retaining a production hostname. No password reset or database rename is needed.

37. The repeated failure identifies the hostname pattern but cannot establish which secret was edited. Compare only the host between @ and the database path with the staging compute, then replace the environment secret. Avoid sharing the connection string or changing passwords. A new run on main can verify the updated configuration independently of earlier attempts.

38. Repeated failures before login gave no evidence about password validity. PR #12 changes only the staging probe. Removing a single pooler suffix from the first hostname label leaves the password unchanged. Comparing the direct hostname digest with the verified staging value and requiring neondb prevents accidental connections to another branch. Recheck the compute in Neon before updating the digest if the endpoint changes. TLS verification and read-only SQL remain mandatory.

39. Connector access and GitHub Actions use separate credentials and network paths. A successful connector query cannot validate the GitHub secret. A connection failure may lack SQLSTATE, so match common errors locally and return only predefined messages. Never print driver text. Explicitly use the runner's default CA file when available to avoid relying on bundled TLS library paths. Retain system fallback, hostname verification, channel binding, the staging host check and read-only SQL.

40. The live GitHub Actions job verified the staging secret and runner connection together. The read-only query confirmed the migration table exists without modifying data. This check does not establish write access, validate each migration, or identify the exact cause of the earlier failure. No further credential changes are indicated by this result.

41. The selected Docker host retains the existing Next.js, FastAPI and FFmpeg runtimes. A dedicated Tunnel network keeps the connector away from the API. Validate the Access signature, issuer, audience and expiry at the origin so a missing edge policy cannot expose MOLA. Keep the database endpoint pin, verified TLS and revision guard. Reuse the staging-only bucket after confirming isolation. Separate cleanup and publication from read-only checks because starting workers may delete expired media and consume compute. No host ports or automatic deployment are needed.

42. An authentication subrequest can retain the original query string. Match the verification path independently of that query while still requiring exactly one valid Access assertion. This avoids denying signed requests for filtered API views and frontend resources.

43. Codespaces can rewrite the preview Origin to localhost. Restrict that case to the configured HTTPS preview hostname on port 8080, a matching Host, same-origin browser fetch metadata and X-Mola. Reject duplicate headers instead of trusting an ambiguous origin. Other deployments retain exact origin matching. No database change is needed.

44. A second proxy rewrite is possible but unconfirmed. Require the configured preview address in a separate client header when Host and Origin both become localhost:8080, retaining same-origin fetch metadata and X-Mola. Show only fixed error labels so testers can distinguish rejected headers, older builds and unknown upstream responses without sharing credentials.

45. Differentiate an initial signed-out session from a rejected login or failed post-login session. Report only endpoint labels, status codes and known rejection reasons. Preserve the password verbatim, avoid account enumeration, and keep all backend checks intact.

46. Reuse one password field with a separate labelled button so people can verify typing without submitting. Switch the existing input type to preserve its value. Mask again on submission and keep recovery codes separate. No authentication or storage changes.


## Preview private images in Library and Storyboard
The previous native select exposed only shortened asset IDs, so customers could not identify a still before choosing it. Use a responsive thumbnail gallery for Library and scene selection, with previews on selected storyboard rows and character portraits. Serve previews through a dedicated authenticated endpoint that retains the existing owner and expiry checks. Local responses use inline JPEG content; remote object redirects override content disposition and MIME type only for the inline preview. Keep the original download route as an attachment. Browser smoke tests upload a disposable image and verify its natural dimensions in Library and Storyboard. No public bucket or unauthenticated media URL is introduced.


## Play private MP4 exports directly in Library
Completed renders are stored as video assets alongside images and audio. A download-only link forces users to save each MP4 before they can identify it. Render the Library video card with a native controls-enabled player and keep a separate download link. Extend the existing authenticated preview route to allow only image/jpeg and video/mp4, preserving ownership and retention checks. Set inline Content-Disposition and the exact media type for both local files and short-lived R2 redirects. The browser can request byte ranges from the file/object response to support seeking. Audio remains download-only. No public media access or upload-policy change.


## Delete photos and videos from Library
Allow owners to permanently remove their own visual media without exposing storage operations or deleting financial history. Use an authenticated DELETE route and the existing object-storage adapter for local files and R2. Retain zero-size asset metadata because jobs, characters and payments may hold foreign keys. Never delete payment proof assets, and block source photos referenced by queued or running exports. A successful storage deletion is followed by a zero-size metadata update and audit record; a storage failure leaves the metadata unchanged so the owner can retry. Remove deleted items from the Library and unsent scene selections in the UI. Audio and account records are outside this action.

## Select landscape or portrait export ratio
The Storyboard export must support both common distribution formats without changing scene timing or billing. Store a validated 16:9 or 9:16 value in each queued job payload. Keep 16:9 as the API and worker fallback so previously queued payloads remain renderable. Use 1280×720 for landscape and 720×1280 for portrait; scale and pad every still to the selected canvas before applying the existing zoom and fade effects. Validate the final MP4 dimensions with FFprobe. Keep the ratio selection inside the export form so it applies to the next render, not to already completed files.

## Admin wallet policy

Persist the waiver on each job so a retry or a later configuration change cannot release a nonexistent hold or skip a previously reserved charge. The server determines eligibility from the current account role. Provider budgets still apply because external generation costs money.

## WaveSpeed model selection
Separate worker profiles isolate provider keys and prevent either worker from claiming the other's jobs. The fixed 720p image endpoint accepts no duration or audio controls. Keep uncertain submissions for invoice review because a second POST could incur another charge. The output downloader pins a public address while preserving HTTPS hostname verification.

2026-12-18 • A separate Codespaces launcher preserves the local PostgreSQL and Cloudflare workflows. Admin drafts work with provider workers off. Paid profiles require a deliberate action because an existing queue can start billing as soon as a worker starts. Each worker receives only its own provider key. Estimates follow the existing server adapters. The internal admin waiver leaves external billing intact.
