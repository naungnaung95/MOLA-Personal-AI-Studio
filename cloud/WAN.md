# Kie Wan 2.6 admin pilot
Paid generation is disabled by default. Keep KIE_ENABLED unset/0. The KIE_API_KEY is passed only to the dedicated worker.
The one-time trial uses an original procedural landscape image, not customer media, and submits exactly one 5-second 720p Wan 2.6 Flash image-to-video task with native audio. It is restricted to 40 Kie credits and an admin user. It does not deduct MOLA wallet credits. Run from cloud/: bash wan-test.sh --spend-40. Re-run the same command only to resume polling an already-created job; never manually submit a replacement if the result is ambiguous.
After the test, inspect audio and the saved MP4 in the admin Library. Check Kie task history and reconcile the provider invoice in Admin. Kie provider pricing can change; the 40-credit cap is enforced in the trial configuration.
For ongoing admin pilot only, explicitly opt in with KIE_ENABLED=1 in the backend and worker environment, then run docker compose --profile kie up -d --build backend frontend kie_worker. To disable, set KIE_ENABLED=0 and recreate backend; stop the worker after active tasks settle.
Kie results are downloaded from allow-listed HTTPS hosts, checked as MP4 for resolution, duration and audio, and stored in MOLA's R2-backed Library. Failed confirmed provider tasks release MOLA holds; uncertain submissions are never automatically resubmitted. Review provider usage/invoices in Admin. Native audio content still requires human listening review.

## Admin Free Generation Mode

Set `MOLA_ADMIN_FREE=1` in the private Compose environment and recreate the backend, render worker and frontend together. This waives MOLA wallet charges for new administrator exports and AI videos. Customers retain normal pricing. The wallet balance stays unchanged. Set the flag to 0 and recreate the backend to restore normal pricing for new jobs.

KIE and fal still bill their connected accounts. Each provider requires separate activation. Check pending jobs before starting a paid worker. Admin invoice review and provider limits still apply. Existing jobs keep their original wallet terms.
