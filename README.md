# teslareceipts

Bulk-download your Tesla charging receipts to a CSV via the Tesla Fleet API.

CSV columns: `start_date, time, location, kwh, total_cost, price_per_kwh, idle_fees`

Mac-friendly: every step is a double-clickable `.command` file. No terminal commands required.

## Prerequisites

1. **A Tesla developer app at https://developer.tesla.com**, configured with:
   - **Allowed Origin**: `https://<your-domain>`
   - **Allowed Redirect URI**: any URL on that origin (e.g. `https://<your-domain>/tesla`)
   - **API**: Vehicle Charging Management
   - **Grant Types**: Authorization Code and Machine-to-Machine

   You'll be issued a `client_id` and `client_secret`.

2. **A way to host one static file** at
   `https://<your-domain>/.well-known/appspecific/com.tesla.3p.public-key.pem`.
   For Astro (or any static site on Cloudflare Pages), just drop the file in
   `public/.well-known/appspecific/` of your site repo and push — Cloudflare
   serves anything under `public/` byte-for-byte at the matching URL.

3. **Python 3** (macOS already has it). If `python3 --version` works in
   Terminal, you're set.

## First-time setup

Run the numbered launchers in order. Each pauses at the end with
"Press any key to close..." so any error stays on screen.

1. **`1-setup.command`** — creates a `.venv`, installs Python deps, copies
   `credentials.example.json` → `credentials.json`, and opens it. Fill in:
   ```json
   {
     "client_id": "...",
     "client_secret": "...",
     "domain": "your-domain.tld",
     "redirect_uri": "https://your-domain.tld/tesla",
     "region": "na"
   }
   ```
   Region is `na` for North America/Asia-Pacific, `eu` for Europe/MEA. Save.

2. **`2-keygen.command`** — generates an EC keypair on your Mac:
   - `private_key.pem` — secret, stays local (gitignored)
   - `com.tesla.3p.public-key.pem` — copy this file into your static-site repo
     at `public/.well-known/appspecific/com.tesla.3p.public-key.pem`, commit,
     push, wait for the deploy. Verify in a browser:
     `https://<your-domain>/.well-known/appspecific/com.tesla.3p.public-key.pem`
     should show text starting with `-----BEGIN PUBLIC KEY-----`.

3. **`3-register.command`** — verifies the PEM URL is reachable and registers
   your domain with Tesla. One-time per region.

4. **`4-auth.command`** — prints a Tesla login URL. Copy it into your browser,
   log in, and Tesla redirects you to `<redirect_uri>?code=...&state=...`. The
   page itself may 522 / fail to load — that's expected if nothing on your
   domain handles `/tesla`. **The auth code is in the address bar regardless.**
   Copy the full URL from the browser address bar and paste it back into the
   still-open terminal window.

   Auth codes are single-use and expire in ~30 seconds. If anything errors,
   redo the browser login from scratch.

## Daily use

**`5-fetch.command`** — writes `receipts.csv` next to the script. The refresh
token is cached in `tokens.json`, so future fetches need no interaction.

## Files

Committed:
- `tesla_receipts.py` — the script
- `1-setup.command` … `5-fetch.command` — Mac launchers
- `requirements.txt` — Python dependencies
- `credentials.example.json` — template

Created locally, gitignored:
- `credentials.json` — your `client_id` / `client_secret`
- `private_key.pem` — keypair private half
- `com.tesla.3p.public-key.pem` — keypair public half (the file you host)
- `tokens.json` — OAuth access + refresh tokens
- `receipts.csv` — output
- `.venv/` — Python virtualenv

## Power-user terminal use (optional)

```sh
.venv/bin/python tesla_receipts.py fetch                              # ./receipts.csv
.venv/bin/python tesla_receipts.py fetch --since 2024-01-01T00:00:00Z
.venv/bin/python tesla_receipts.py fetch --vin 5YJ... --out ~/charges.csv
```

Subcommands: `keygen`, `register`, `auth`, `fetch`.

## Troubleshooting

- **`Not authenticated. Run: 4-auth.command`** when running `5-fetch.command` —
  step 4 didn't actually save tokens. Re-run `4-auth.command` and watch for the
  error message before pressing a key.
- **`Token exchange failed (400): ... invalid_grant`** — the code is already
  used or has expired (~30 second window). Restart `4-auth.command` for a fresh
  code.
- **`State mismatch — restart auth.`** — you pasted a callback URL from an
  earlier run of `4-auth.command`. Each run generates a fresh state value;
  always use the URL from the most recent run.
- **`PEM not served correctly`** from `3-register.command` — Tesla can't fetch
  your public key. Open the URL in a browser to confirm it serves the PEM. Make
  sure the file is in `public/.well-known/appspecific/` (Astro) or the
  static-asset folder for your framework, and that the deploy has finished.

## Under the hood

Calls `GET /api/1/dx/charging/history` (paginated, `pageSize=50`) on
`fleet-api.prd.{na,eu}.vn.cloud.tesla.com`. Scope: `vehicle_charging_cmds`.
For each session it pulls `siteLocationName`, `chargeStartDateTime`, and the
`fees[]` array; `kwh` and the per-kWh price come from the `CHARGING` fee row,
`idle_fees` from the `IDLE_FEE` row, `total_cost` is the sum across all fees.
