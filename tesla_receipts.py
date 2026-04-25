#!/usr/bin/env python3
"""Bulk-download Tesla charging receipts to a CSV via the Fleet API."""

import argparse
import csv
import json
import os
import secrets
import sys
import time
import urllib.parse
from pathlib import Path

import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

SCRIPT_DIR = Path(__file__).parent.resolve()
CREDENTIALS_PATH = SCRIPT_DIR / "credentials.json"
TOKENS_PATH = SCRIPT_DIR / "tokens.json"
PRIVATE_KEY_PATH = SCRIPT_DIR / "private_key.pem"
PUBLIC_KEY_PATH = SCRIPT_DIR / "public-key.pem"

AUTH_URL = "https://auth.tesla.com/oauth2/v3/authorize"
TOKEN_URL = "https://fleet-auth.prd.vn.cloud.tesla.com/oauth2/v3/token"
SCOPES = "openid offline_access vehicle_charging_cmds"

REGIONS = {
    "na": "https://fleet-api.prd.na.vn.cloud.tesla.com",
    "eu": "https://fleet-api.prd.eu.vn.cloud.tesla.com",
}


def load_config() -> dict:
    if not CREDENTIALS_PATH.exists():
        sys.exit(
            f"No credentials at {CREDENTIALS_PATH}.\n"
            f"Copy credentials.example.json -> credentials.json and fill it in."
        )
    cfg = json.loads(CREDENTIALS_PATH.read_text())
    missing = [k for k in ("client_id", "client_secret", "domain", "redirect_uri", "region") if not cfg.get(k)]
    if missing:
        sys.exit(f"credentials.json is missing: {', '.join(missing)}")
    if cfg["region"] not in REGIONS:
        sys.exit(f"region must be one of {list(REGIONS)}")
    return cfg


def load_tokens() -> dict | None:
    if not TOKENS_PATH.exists():
        return None
    return json.loads(TOKENS_PATH.read_text())


def save_tokens(tokens: dict) -> None:
    TOKENS_PATH.write_text(json.dumps(tokens, indent=2))
    os.chmod(TOKENS_PATH, 0o600)


def base_url(cfg: dict) -> str:
    return REGIONS[cfg["region"]]


def cmd_keygen(_args: argparse.Namespace) -> None:
    cfg = load_config()
    if PRIVATE_KEY_PATH.exists() and PUBLIC_KEY_PATH.exists():
        print(f"Keypair already exists at {PRIVATE_KEY_PATH} and {PUBLIC_KEY_PATH}.")
        print("Delete both files first if you want to regenerate.")
    else:
        priv = ec.generate_private_key(ec.SECP256R1())
        PRIVATE_KEY_PATH.write_bytes(
            priv.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption(),
            )
        )
        os.chmod(PRIVATE_KEY_PATH, 0o600)
        PUBLIC_KEY_PATH.write_bytes(
            priv.public_key().public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo,
            )
        )
        print(f"Wrote {PRIVATE_KEY_PATH} (keep secret)")
        print(f"Wrote {PUBLIC_KEY_PATH}  (host this)")

    public_pem = PUBLIC_KEY_PATH.read_text()
    target_url = f"https://{cfg['domain']}/.well-known/appspecific/com.tesla.3p.public-key.pem"
    print()
    print(f"Host {PUBLIC_KEY_PATH.name} so it is reachable at:")
    print(f"  {target_url}")
    print()
    print("Cloudflare Worker — create a Worker, route the URL above to it, paste:")
    print()
    print("  export default {")
    print("    async fetch() {")
    print("      return new Response(`" + public_pem.rstrip() + "\\n`, {")
    print('        headers: { "content-type": "application/x-pem-file" }')
    print("      });")
    print("    }")
    print("  };")
    print()
    print("Once the URL serves the PEM, run: 3-register.command")


def cmd_register(_args: argparse.Namespace) -> None:
    cfg = load_config()
    if not PUBLIC_KEY_PATH.exists():
        sys.exit("No public-key.pem. Run: 2-keygen.command first.")

    public_pem = PUBLIC_KEY_PATH.read_text()
    target_url = f"https://{cfg['domain']}/.well-known/appspecific/com.tesla.3p.public-key.pem"

    print(f"Verifying {target_url} ...")
    try:
        r = requests.get(target_url, timeout=10)
    except requests.RequestException as e:
        sys.exit(f"Could not reach {target_url}: {e}")
    if r.status_code != 200 or "BEGIN PUBLIC KEY" not in r.text:
        sys.exit(
            f"PEM not served correctly (status {r.status_code}).\n"
            f"Body starts with: {r.text[:120]!r}"
        )
    if r.text.strip() != public_pem.strip():
        print("WARNING: served PEM differs from local public-key.pem. Continuing anyway.")
    print("PEM reachable.")

    audience = base_url(cfg)
    print("Requesting partner token ...")
    r = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "client_credentials",
            "client_id": cfg["client_id"],
            "client_secret": cfg["client_secret"],
            "scope": SCOPES,
            "audience": audience,
        },
        timeout=15,
    )
    if r.status_code >= 400:
        sys.exit(f"Partner token request failed ({r.status_code}): {r.text}")
    partner_token = r.json()["access_token"]

    print(f"Registering domain {cfg['domain']} ...")
    r = requests.post(
        f"{audience}/api/1/partner_accounts",
        headers={"Authorization": f"Bearer {partner_token}"},
        json={"domain": cfg["domain"]},
        timeout=15,
    )
    if r.status_code >= 400:
        sys.exit(f"Register failed ({r.status_code}): {r.text}")
    print("Registered.")
    print("Next: 4-auth.command")


def cmd_auth(_args: argparse.Namespace) -> None:
    cfg = load_config()
    state = secrets.token_urlsafe(16)
    qs = urllib.parse.urlencode(
        {
            "response_type": "code",
            "client_id": cfg["client_id"],
            "redirect_uri": cfg["redirect_uri"],
            "scope": SCOPES,
            "state": state,
            "prompt": "login",
        }
    )
    print()
    print("Open this URL in your browser, log in with your Tesla owner account:")
    print()
    print(f"  {AUTH_URL}?{qs}")
    print()
    print(f"You will be redirected to {cfg['redirect_uri']}?code=...&state=...")
    print("(The page may not load — that's fine, just copy the URL from the address bar.)")
    print()
    callback = input("Paste the full redirect URL here: ").strip()
    parsed = urllib.parse.urlparse(callback)
    qs_d = urllib.parse.parse_qs(parsed.query)
    if qs_d.get("state", [None])[0] != state:
        sys.exit("State mismatch — restart auth.")
    code = qs_d.get("code", [None])[0]
    if not code:
        sys.exit("No 'code' parameter in pasted URL.")

    print("Exchanging code for tokens ...")
    r = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "authorization_code",
            "client_id": cfg["client_id"],
            "client_secret": cfg["client_secret"],
            "code": code,
            "redirect_uri": cfg["redirect_uri"],
            "audience": base_url(cfg),
        },
        timeout=15,
    )
    if r.status_code >= 400:
        sys.exit(f"Token exchange failed ({r.status_code}): {r.text}")
    body = r.json()
    save_tokens(
        {
            "access_token": body["access_token"],
            "refresh_token": body["refresh_token"],
            "expires_at": int(time.time()) + int(body.get("expires_in", 28800)) - 60,
        }
    )
    print(f"Saved tokens to {TOKENS_PATH}")
    print("Next: 5-fetch.command")


def get_access_token(cfg: dict) -> str:
    tokens = load_tokens()
    if not tokens:
        sys.exit("Not authenticated. Run: 4-auth.command")
    if tokens.get("expires_at", 0) > int(time.time()):
        return tokens["access_token"]

    r = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "refresh_token",
            "client_id": cfg["client_id"],
            "refresh_token": tokens["refresh_token"],
        },
        timeout=15,
    )
    if r.status_code >= 400:
        sys.exit(f"Refresh failed ({r.status_code}): {r.text}\nRun: 4-auth.command")
    body = r.json()
    tokens["access_token"] = body["access_token"]
    if "refresh_token" in body:
        tokens["refresh_token"] = body["refresh_token"]
    tokens["expires_at"] = int(time.time()) + int(body.get("expires_in", 28800)) - 60
    save_tokens(tokens)
    return tokens["access_token"]


def _extract_records(body) -> list:
    if isinstance(body, list):
        return body
    for key_path in (("response", "data"), ("data",), ("response",), ("chargingHistory",)):
        cur = body
        ok = True
        for k in key_path:
            if isinstance(cur, dict) and k in cur:
                cur = cur[k]
            else:
                ok = False
                break
        if ok and isinstance(cur, list):
            return cur
    raise ValueError(f"Unexpected response shape: {json.dumps(body)[:300]}")


def fetch_history(cfg: dict, token: str, vin: str | None, since: str | None) -> list:
    url = f"{base_url(cfg)}/api/1/dx/charging/history"
    headers = {"Authorization": f"Bearer {token}"}
    page_size = 50
    page = 1
    all_records: list = []
    while True:
        params: dict = {"pageNo": page, "pageSize": page_size}
        if vin:
            params["vin"] = vin
        if since:
            params["startTime"] = since
        r = requests.get(url, headers=headers, params=params, timeout=30)
        if r.status_code >= 400:
            sys.exit(f"Fetch failed ({r.status_code}): {r.text}")
        records = _extract_records(r.json())
        if not records:
            break
        all_records.extend(records)
        if len(records) < page_size:
            break
        page += 1
    return all_records


def _f(v) -> float:
    try:
        return float(v) if v is not None else 0.0
    except (TypeError, ValueError):
        return 0.0


def to_row(rec: dict) -> dict:
    fees = rec.get("fees") or []
    charging = next((f for f in fees if f.get("feeType") == "CHARGING"), None)
    idle = next((f for f in fees if f.get("feeType") == "IDLE_FEE"), None)

    kwh = _f(charging.get("usageBase")) if charging else 0.0
    charging_total = _f(charging.get("totalDue")) if charging else 0.0
    total_cost = sum(_f(f.get("totalDue")) for f in fees)
    idle_fees = _f(idle.get("totalDue")) if idle else 0.0
    price_per_kwh = round(charging_total / kwh, 4) if kwh > 0 else ""

    dt = rec.get("chargeStartDateTime", "") or ""
    if "T" in dt:
        date_part, _, time_part = dt.partition("T")
        time_part = time_part.split("+")[0].split("-")[0].rstrip("Z")
    else:
        date_part, time_part = dt, ""

    return {
        "start_date": date_part,
        "time": time_part,
        "location": rec.get("siteLocationName", ""),
        "kwh": kwh,
        "total_cost": round(total_cost, 2),
        "price_per_kwh": price_per_kwh,
        "idle_fees": round(idle_fees, 2),
    }


def cmd_fetch(args: argparse.Namespace) -> None:
    cfg = load_config()
    token = get_access_token(cfg)
    print("Fetching charging history ...")
    records = fetch_history(cfg, token, vin=args.vin, since=args.since)
    print(f"Got {len(records)} sessions.")

    fieldnames = [
        "start_date",
        "time",
        "location",
        "kwh",
        "total_cost",
        "price_per_kwh",
        "idle_fees",
    ]
    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = SCRIPT_DIR / out_path
    with out_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for rec in records:
            w.writerow(to_row(rec))
    print(f"Wrote {out_path}")


def main() -> None:
    p = argparse.ArgumentParser(description="Tesla charging receipts -> CSV")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("keygen", help="generate EC keypair and write public-key.pem")
    sub.add_parser("register", help="register your domain with Tesla (one-time)")
    sub.add_parser("auth", help="run the OAuth authorization-code flow")
    f = sub.add_parser("fetch", help="fetch charging history -> CSV")
    f.add_argument("--out", default="receipts.csv", help="output CSV path")
    f.add_argument("--vin", default=None, help="filter to one VIN")
    f.add_argument("--since", default=None, help="ISO datetime, e.g. 2024-01-01T00:00:00Z")
    args = p.parse_args()
    {
        "keygen": cmd_keygen,
        "register": cmd_register,
        "auth": cmd_auth,
        "fetch": cmd_fetch,
    }[args.cmd](args)


if __name__ == "__main__":
    main()
