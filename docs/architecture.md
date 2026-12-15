# Cloud pilot
Caddy routes /api/* to FastAPI and remaining paths to Next.js. PostgreSQL stores metadata and a render queue. A separate FFmpeg worker leases a job for 25 minutes and finishes in a new transaction. Only the renderer claims work. No paid AI worker is running. Local media uses a shared volume. R2 is an optional unverified backend.

For 10 testers measure queue age, render time, failed attempts, disk, request latency and invoice deltas. Before 100 registrations, load-test competing reservations, account isolation, slow uploads and worker crashes. Add workers only after checking CPU, memory and database headroom.
