# teslareceipts

Bulk-download your Tesla charging receipts to a CSV via the Tesla Fleet API.

CSV columns: `start_date, time, location, kwh, total_cost, price_per_kwh, idle_fees`

## Prerequisites

A Tesla developer app at https://developer.tesla.com with:

- **Allowed Origin**: `https://martinot.ca` (your domain)
- **Allowed Redirect URI**: `https://martinot.ca/tesla` (or any URL on that origin)
- **API**: Vehicle Charging Management
- **Grant Types**: Authorization Code and Machine-to-Machine
- A `client_id` and `client_secret`

You also need to be able to host one static file at
`https://<your-domain>/.well-known/appspecific/com.tesla.3p.public-key.pem`
during the one-time `register` step (Cloudflare Worker works great — the
`register` command prints a copy-paste snippet).

## Install

```sh
pip install -r requirements.txt
```

## First-time setup

```sh
python tesla_receipts.py init       # writes ~/.teslareceipts/config.json
python tesla_receipts.py register   # generates keypair, prints PEM, registers your domain
python tesla_receipts.py auth       # browser login, paste redirect URL back
```

## Daily use

```sh
python tesla_receipts.py fetch                       # writes ./receipts.csv
python tesla_receipts.py fetch --out ~/charges.csv
python tesla_receipts.py fetch --since 2024-01-01T00:00:00Z
python tesla_receipts.py fetch --vin 5YJ...
```

The refresh token is cached in `~/.teslareceipts/tokens.json`, so subsequent
`fetch` runs need no further interaction.

## Files written

- `~/.teslareceipts/config.json` — client_id, client_secret, domain, redirect_uri, region
- `~/.teslareceipts/tokens.json` — access + refresh token
- `~/.teslareceipts/private_key.pem` / `public_key.pem` — partner-registration keypair
