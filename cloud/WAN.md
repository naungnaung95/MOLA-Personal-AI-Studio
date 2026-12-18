# Kie Wan 2.6 admin pilot
Paid generation is disabled by default. Keep KIE_ENABLED unset/0. The KIE_API_KEY is passed only to the dedicated worker.
The one-time trial uses an original procedural landscape image, not customer media, and submits exactly one 5-second 720p Wan 2.6 Flash image-to-video task with native audio. It is restricted to 40 Kie credits and an admin user. It does not deduct MOLA wallet credits. Run from cloud/: bash wan-test.sh --spend-40. Re-run the same command only to resume polling an already-created job; never manually submit a replacement if the result is ambiguous.
After the test, inspect audio and the saved MP4 in the admin Library. Check Kie task history and reconcile the provider invoice in Admin. Kie provider pricing can change; the 40-credit cap is enforced in the trial configuration.
For ongoing admin pilot only, explicitly opt in with KIE_ENABLED=1 in the backend and worker environment, then run docker compose --profile kie up -d --build backend frontend kie_worker. To disable, set KIE_ENABLED=0 and recreate backend; stop the worker after active tasks settle.
Kie results are downloaded from allow-listed HTTPS hosts, checked as MP4 for resolution, duration and audio, and stored in MOLA's R2-backed Library. Failed confirmed provider tasks release MOLA holds; uncertain submissions are never automatically resubmitted. Review provider usage/invoices in Admin. Native audio content still requires human listening review.

## Admin Free Generation Mode

Set `MOLA_ADMIN_FREE=1` in the private Compose environment and recreate the backend, render worker and frontend together. This waives MOLA wallet charges for new administrator exports and AI videos. Customers retain normal pricing. The wallet balance stays unchanged. Set the flag to 0 and recreate the backend to restore normal pricing for new jobs.

KIE and fal still bill their connected accounts. Each provider requires separate activation. Check pending jobs before starting a paid worker. Admin invoice review and provider limits still apply. Existing jobs keep their original wallet terms.

## Wan 2.2 5B on WaveSpeed

This optional admin model uses a single WaveSpeed API key and requires R2. It sends a short-lived signed image URL and the prompt to WaveSpeed. The provider controls clip length and offers no audio or resolution selector on this 720p endpoint. The displayed estimate is USD 0.05 per submission. The default wallet cost is 1 MOLA credit, waived in Admin Free Generation Mode. Provider charges still apply.

1. Add WAVESPEED_API_KEY as a private Codespaces secret for this repository. Keep the value out of source control and browser code. Make the secret available to the shell before continuing.
2. From cloud/ run the following, preserving your existing KIE and admin flags. Check for queued work before starting a worker.

```bash
: "${WAVESPEED_API_KEY:?WaveSpeed key missing}"
export WAVESPEED_ENABLED=1
docker compose --profile wavespeed up -d --build backend frontend wavespeed_worker
docker compose --profile wavespeed exec -T wavespeed_worker python -c 'import wavespeed; print("USD balance", wavespeed.balance())'
```

3. In Studio select Wan 2.2 5B, a project and a Library image. Review the prompt and estimated cost before confirming. The MP4 appears in the Library after validation. KIE credits cannot fund WaveSpeed jobs.
4. Reconcile WaveSpeed charges in Admin invoice review, including uncertain or failed requests. A job stuck in wave_sending needs a provider history check before any new submission. Never automatically resubmit a timed-out prediction.
5. To disable new submissions set WAVESPEED_ENABLED=0 and recreate the backend. After queued work settles, stop wavespeed_worker. Shell exports last only for the current shell.

[WaveSpeed API reference](https://wavespeed.ai/docs/docs-api/wavespeed-ai/wan-2.2/i2v-5b-720p)
