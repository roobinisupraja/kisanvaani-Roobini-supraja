# Demo checklist

- Load the synthetic PostgreSQL tables and Qdrant collection using the [README](README.md). For native services use the initialization commands in the same document.
- Confirm the frontend opens, `/healthz` and `/readyz` return HTTP 200, and `/api/status` reports ready PostgreSQL and Qdrant.
- Prepare the three browser profiles, local demo tokens, and JPEG fixtures listed in [Demo data](DEMO_DATA.md). Verify the Support view in each profile.
- Rehearse the [demo script](DEMO_SCRIPT.md) at desktop and phone widths. If using voice, grant microphone access on localhost and confirm playback with a short question.
- Expired or rejected sign-in can be recovered by issuing a fresh token for the same subject. If the ticket is absent from the expert list, confirm the ticket language and assignment in the owner view. If review already started, resume the existing ticket.
- If microphone permission is denied or speech providers fail, switch to text or use an approved WAV upload when STT is available. If image inference fails, show the quality result and ticket fallback. If data readiness fails, check backend, PostgreSQL and Qdrant logs before restarting. Preserve the named volumes.
- Rehearse on a synthetic database. Tickets and photos from the browser demo persist and should be left in that disposable environment.
