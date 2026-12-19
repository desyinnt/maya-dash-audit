#!/usr/bin/env python3
"""Snapshot of MAYAChain's DASH state: version, halts, vault balances, price."""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (COINGECKO, MAYANODE, MIDGARD, VAULTS, fetch, header,  # noqa: E402
                    write_json)

GLOBAL_KEYS = ("HALTSIGNING", "HALTTRADING", "HALTCHURNING", "MAXOUTBOUNDATTEMPTS", "STOPFUNDYGGDRASIL")


def main():
    header("01  MAYAChain DASH status snapshot")
    snap = {"queried_at_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime())}
    snap["version"] = fetch(f"{MAYANODE}/mayachain/version", cache=False)
    mimir = fetch(f"{MAYANODE}/mayachain/mimir", cache=False)
    snap["mimir"] = {k: v for k, v in mimir.items() if "DASH" in k or k in GLOBAL_KEYS}
    snap["dash_inbound"] = [{k: x.get(k) for k in ("chain", "address", "halted", "chain_trading_paused",
                                                   "gas_rate", "gas_rate_units", "outbound_fee")}
                            for x in fetch(f"{MAYANODE}/mayachain/inbound_addresses", cache=False)
                            if x["chain"] == "DASH"]
    known = {v["pubkey"]: k for k, v in VAULTS.items()}
    snap["asgard_dash"] = [{"vault": known.get(v["pub_key"], v["pub_key"]), "status": v["status"],
                            "DASH.DASH": next((c["amount"] for c in v["coins"] if c["asset"] == "DASH.DASH"), "0")}
                           for v in fetch(f"{MAYANODE}/mayachain/vaults/asgard", cache=False)]
    prices = {}
    try:
        p = fetch(f"{MIDGARD}/pool/DASH.DASH", cache=False)
        prices["maya_pool_DASH"] = {"assetPriceUSD": float(p["assetPriceUSD"]), "status": p["status"]}
    except Exception as e:
        prices["maya_pool_DASH"] = {"error": str(e)}
    try:
        prices["coingecko_dash_usd"] = fetch(f"{COINGECKO}/simple/price?ids=dash&vs_currencies=usd",
                                             cache=False)["dash"]["usd"]
    except Exception as e:
        prices["coingecko_dash_usd"] = {"error": str(e)}
    snap["prices"] = prices

    print("version:", snap["version"])
    print("DASH-related and global mimir:", snap["mimir"])
    print("DASH inbound:", snap["dash_inbound"])
    for v in snap["asgard_dash"]:
        print(f"  vault …{v['vault']} {v['status']} DASH {int(v['DASH.DASH']) / 1e8:.8f}")
    print("prices:", prices)
    write_json("maya_status.json", snap)


if __name__ == "__main__":
    main()
