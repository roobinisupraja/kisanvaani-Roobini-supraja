# Demo checklist

- Load the synthetic PostgreSQL tables and Qdrant collection using the [README](README.md). For native services use the initialization commands in the same document.
- Confirm the guest frontend opens at `http://127.0.0.1:3000`. Check `http://127.0.0.1:8000/healthz` and `http://127.0.0.1:8000/readyz` for HTTP 200. Check the backend at `http://127.0.0.1:8000/api/status` for ready PostgreSQL and Qdrant.
- Prepare three browser profiles, short-lived synthetic account tokens, and the JPEG fixtures. Open Support or Profile before signing in and verify the sign-in prompt and the resulting Support view in each profile. [Demo data](DEMO_DATA.md)
- Rehearse the [demo script](DEMO_SCRIPT.md) at desktop and phone widths. If using voice, grant microphone access on localhost and confirm playback with a short question.
- Expired or rejected sign-in can be recovered by issuing a fresh token for the same subject. If the ticket is absent from the expert list, confirm the ticket language and assignment in the owner view. If review already started, resume the existing ticket.
- If microphone permission is denied or speech providers fail, switch to text or use an approved WAV upload when STT is available. If image inference fails, show the quality result and ticket fallback. If data readiness fails, check backend, PostgreSQL and Qdrant logs before restarting. Preserve the named volumes.
- Rehearse on a synthetic database. Tickets and photos from the browser demo persist and should be left in that disposable environment.
- Hosted CI verified Compose startup, API readiness and repeat initialization. To verify Docker volume persistence, use a disposable stack, create a test ticket, record PostgreSQL and Qdrant counts, run `docker compose down` and `docker compose up --wait --wait-timeout 360`, then recheck readiness, the ticket and both counts. This restart check remains open.
