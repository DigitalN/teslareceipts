# teslareceipts

Bulk-download your Tesla charging receipts to a CSV via the Tesla Fleet API.

CSV columns: `start_date, time, location, kwh, total_cost, price_per_kwh, idle_fees`

Mac-friendly: every step is a double-clickable `.command` file. No terminal commands required.

## Prerequisites

A Tesla developer app at https://developer.tesla.com with:

- **Allowed Origin**: `https://martinot.ca` (your domain)
- **Allowed Redirect URI**: `https://martinot.ca/tesla` (or any URL on that origin)
- **API**: Vehicle Charging Management
- **Grant Types**: Authorization Code and Machine-to-Machine
- A `client_id` and `client_secret`

You also need the ability to host one static file at
`https://<your-domain>/.well-known/appspecific/com.tesla.3p.public-key.pem`
once during the register step. A Cloudflare Worker works great — `2-keygen.command`
prints a copy-paste snippet.

## First-time setup (about 5 minutes)

Run the launchers in order — they're numbered.

1. **Double-click `1-setup.command`**
   Creates a Python virtualenv, installs dependencies, copies
   `credentials.example.json` → `credentials.json`, and opens it in your editor.
   Fill in `client_id` and `client_secret`, save the file.

2. **Double-click `2-keygen.command`**
   Generates an EC keypair on your Mac. Writes:
   - `private_key.pem` — keep secret, stays on your Mac (gitignored)
   - `com.tesla.3p.public-key.pem` — drop this file into your static site at
     `public/.well-known/appspecific/com.tesla.3p.public-key.pem` (Astro) or the
     equivalent path for your framework. It must be reachable at
     `https://<your-domain>/.well-known/appspecific/com.tesla.3p.public-key.pem`.

3. **Double-click `3-register.command`**
   Verifies the PEM is reachable, then registers your domain with Tesla. One-time.
   (After this succeeds you can take the Worker down if you want — Tesla doesn't
   re-fetch the PEM for read-only use.)

4. **Double-click `4-auth.command`**
   Prints a Tesla login URL. Open it in your browser, log in, and you'll be
   redirected to `https://martinot.ca/tesla?code=...&state=...`. The page may
   not load — that's fine, just copy the URL from the address bar and paste it
   back into the terminal window.

## Daily use

**Double-click `5-fetch.command`** — writes `receipts.csv` next to the script.

The refresh token is cached in `tokens.json` so future fetches need no further
interaction.

## Files

Committed:
- `tesla_receipts.py` — the actual script
- `*.command` — Mac launchers
- `requirements.txt`
- `credentials.example.json`

Created locally, gitignored:
- `credentials.json` — your client_id/secret
- `private_key.pem` — keypair private half
- `com.tesla.3p.public-key.pem` — keypair public half (the file you host)
- `tokens.json` — OAuth tokens
- `receipts.csv` — output
- `.venv/` — Python virtualenv

## Power-user terminal use (optional)

```sh
.venv/bin/python tesla_receipts.py fetch --since 2024-01-01T00:00:00Z
.venv/bin/python tesla_receipts.py fetch --vin 5YJ... --out ~/charges.csv
```
