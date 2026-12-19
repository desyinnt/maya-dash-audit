"""Shared helpers for the read-only DASH evidence scripts.

Every script in this directory only performs HTTP GET queries against
public, read-only APIs. Nothing is signed, broadcast or submitted.

Responses are cached under ../cache so that a re-run does not hit the APIs
again. Set AUDIT_NO_CACHE=1 to force fresh queries.
"""

import base64
import csv
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CACHE_DIR = os.path.join(ROOT, "cache")
EVIDENCE_DIR = os.path.join(ROOT, "evidence")
USER_AGENT = "maya-incident-audit/1.0 (read-only research)"

MAYANODE = "https://mayanode.mayachain.info"
MIDGARD = "https://midgard.mayachain.info/v2"
TENDERMINT = "https://tendermint.mayachain.info"
INSIGHT = "https://insight.dash.org/insight-api"
GITLAB = "https://gitlab.com/api/v4"
COINGECKO = "https://api.coingecko.com/api/v3"

# MAYAChain Asgard vaults active on 2026-12-18 and their DASH addresses.
VAULTS = {
    "rgju0n3tcm": {
        "pubkey": "mayapub1addwnpepqtlu5fw4kfy263rvhlxe8gjfqtgymjd0avtscrekcdfyarh8qrgju0n3tcm",
        "DASH": "XpQNXh3LriWwPiVUKnJzE9HdXTQdoHCApH",
    },
    "shjsm28zt8": {
        "pubkey": "mayapub1addwnpepqg23aru50fek4rkyxzh6dnxesw2fl4jjl3vuz3r6ytqffrv79shjsm28zt8",
        "DASH": "XoMukgFZVf2TnBvhhgWWg1eJJUdfHLWEpC",
    },
    "gw7sks62ev": {
        "pubkey": "mayapub1addwnpepqwfr3pv4lta4p9vk8v9348tqzlxxt0fvdfm3lupgfp8wl7n6zgw7sks62ev",
        "DASH": "XoZKk1h2REdnyzaRaVp8qN9TqTTgruez7f",
    },
}
DASH_VAULTS = {v["DASH"]: k for k, v in VAULTS.items()}

DASH_EXPLOITER = "XqnEDWLuCvJkUkgXdKq7neCF2dBLErXMJv"
DASH_STUFFER = "XhxZLdMnZPwT5x5jjENJ9iVSf6nYWNXfKN"
DASH_PLATFORM_HOT = "Xya6xXcH1ovznUoQrQnVwN6BGGLeaPoykE"
DASH_DEPOSIT_ADDRS = [
    "XoHD1WJgfZB27VJ9668svZXnw7rLX7dizh",
    "XbqYBziHsXKLHSzc1p6C721gHSL3LH5EEE",
    "XwrJQVuh4urLe48ja34wgTo7cgwNGWdxnN",
]
DASH_TRIPLE_INHASH = "AACCBA1D3A6F23A524135004447C8E55CCC64988369123D2DA8978B67786F745"


def _cache_path(key):
    return os.path.join(CACHE_DIR, hashlib.sha256(key.encode()).hexdigest()[:32] + ".json")


def fetch(url, body=None, retries=5, timeout=90, cache=True):
    """GET (or POST JSON when body is given) and return parsed JSON."""
    key = url + ("|" + json.dumps(body, sort_keys=True) if body is not None else "")
    path = _cache_path(key)
    use_cache = cache and os.environ.get("AUDIT_NO_CACHE") != "1"
    if use_cache and os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    data = None
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, data=data, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                parsed = json.loads(r.read().decode())
            os.makedirs(CACHE_DIR, exist_ok=True)
            with open(path, "w") as f:
                json.dump(parsed, f)
            return parsed
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (400, 401, 403, 404):
                raise
        except Exception as e:  # network hiccup, rate limit, bad JSON
            last = e
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"failed after {retries} attempts: {url}: {last}")


def decode_attr(s):
    """Tendermint event attributes may be plain or base64-encoded."""
    if s is None:
        return ""
    try:
        b = base64.b64decode(s, validate=True).decode("utf8")
        if b.isprintable():
            return b
    except Exception:
        pass
    return s


def utc(ts):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(ts))


def sats(v):
    """Decimal string/float coin amount -> integer base units (1e8)."""
    return int(round(float(v) * 1e8))


def write_csv(name, header, rows):
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    path = os.path.join(EVIDENCE_DIR, name)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"  wrote evidence/{name} ({len(rows)} rows)")


def write_json(name, obj):
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    path = os.path.join(EVIDENCE_DIR, name)
    with open(path, "w") as f:
        json.dump(obj, f, indent=2, sort_keys=True)
    print(f"  wrote evidence/{name}")


def dash_memo(tx):
    """Return the OP_RETURN memo of an Insight transaction, if any."""
    for o in tx.get("vout", []):
        h = o.get("scriptPubKey", {}).get("hex", "")
        if h.startswith("6a") and len(h) > 4:
            b = bytes.fromhex(h[2:])
            if b[0] < 0x4C:
                return b[1:1 + b[0]].decode("utf8", "replace")
            if b[0] == 0x4C:
                return b[2:2 + b[1]].decode("utf8", "replace")
    return None


def insight_address_txs(address, max_pages=200):
    """All transactions of a DASH address via Insight (10 per page)."""
    out = {}
    first = fetch(f"{INSIGHT}/txs/?address={address}&pageNum=0")
    pages = int(first.get("pagesTotal", 1))
    if pages > max_pages:
        raise RuntimeError(f"{address} has {pages} pages; refusing to crawl")
    for t in first["txs"]:
        out[t["txid"]] = t
    for p in range(1, pages):
        for t in fetch(f"{INSIGHT}/txs/?address={address}&pageNum={p}")["txs"]:
            out[t["txid"]] = t
    return out


def insight_multi_txs(addresses):
    """All transactions touching any of several DASH addresses."""
    joined = ",".join(addresses)
    first = fetch(f"{INSIGHT}/addrs/{joined}/txs?from=0&to=50")
    total = int(first["totalItems"])
    out = {t["txid"]: t for t in first["items"]}
    for start in range(50, total, 50):
        page = fetch(f"{INSIGHT}/addrs/{joined}/txs?from={start}&to={start + 50}")
        for t in page["items"]:
            out[t["txid"]] = t
    return out, total


def tendermint_events(height):
    """Decoded (type, attributes) list for every event in a MAYAChain block."""
    r = fetch(f"{TENDERMINT}/block_results?height={height}")["result"]
    raw = []
    for k in ("begin_block_events", "end_block_events", "finalize_block_events"):
        raw += r.get(k) or []
    for t in r.get("txs_results") or []:
        raw += t.get("events") or []
    return [(e["type"], {decode_attr(a.get("key")): decode_attr(a.get("value")) for a in e.get("attributes", [])}) for e in raw]


def header(title):
    print("=" * 78)
    print(title)
    print("=" * 78)
    sys.stdout.flush()
