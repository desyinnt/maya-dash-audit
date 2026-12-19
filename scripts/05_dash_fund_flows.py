#!/usr/bin/env python3
"""Reconcile every DASH flow of the exploiting address and follow the exit."""

import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (DASH_DEPOSIT_ADDRS, DASH_EXPLOITER, DASH_PLATFORM_HOT,  # noqa: E402
                    DASH_STUFFER, DASH_VAULTS, INSIGHT, fetch, header,
                    insight_address_txs, sats, utc, write_json)


def main():
    header("05  DASH fund flows of " + DASH_EXPLOITER)
    txs = insight_address_txs(DASH_EXPLOITER)
    info = fetch(f"{INSIGHT}/addr/{DASH_EXPLOITER}/?noTxList=1", cache=False)
    print(f"transactions: {len(txs)} (Insight count {info['txApperances']}), balance {info['balance']} DASH")
    cat, fees = collections.Counter(), 0
    ext_in, ext_out = [], collections.defaultdict(int)
    for t in sorted(txs.values(), key=lambda t: t.get("time", 0)):
        ins = [(i.get("addr"), sats(i["value"])) for i in t["vin"]]
        outs = [(a, sats(o["value"])) for o in t["vout"]
                for a in (o["scriptPubKey"].get("addresses") or ["OP_RETURN"])]
        mine_in = sum(v for a, v in ins if a == DASH_EXPLOITER)
        if mine_in == 0:
            k = "from_vault" if any(a in DASH_VAULTS for a, _ in ins) else "from_external"
            got = sum(v for a, v in outs if a == DASH_EXPLOITER)
            cat[k] += got
            if k == "from_external":
                ext_in.append((utc(t["time"]), t["txid"], sorted({a for a, _ in ins}), got))
        else:
            fees += sats(t["fees"])
            for a, v in outs:
                if a == DASH_EXPLOITER:
                    continue
                k = "to_vault" if a in DASH_VAULTS else "to_external"
                cat[k] += v
                if k == "to_external":
                    ext_out[(utc(t["time"]), t["txid"], a)] += v
    bal = cat["from_external"] + cat["from_vault"] - cat["to_vault"] - cat["to_external"] - fees
    print({k: v / 1e8 for k, v in cat.items()}, "fees", fees / 1e8, "reconciled balance", bal / 1e8)
    print("external funding:")
    for x in ext_in:
        print(f"  {x[0]} {x[1]} from {x[2]} {x[3] / 1e8} DASH")
    print("external outputs (grouped per tx and recipient):")
    for (tm, txid, a), v in sorted(ext_out.items()):
        print(f"  {tm} {txid} -> {a} {v / 1e8:.8f} DASH")

    follow = {}
    for a in DASH_DEPOSIT_ADDRS:
        ai = fetch(f"{INSIGHT}/addr/{a}/?noTxList=1", cache=False)
        hist = fetch(f"{INSIGHT}/txs/?address={a}&pageNum=0", cache=False)["txs"]
        spent_in = [t for t in hist if a in {i.get("addr") for i in t["vin"]}]
        follow[a] = {"balance": ai["balance"], "tx_count": ai["txApperances"],
                     "spent_by": [t["txid"] for t in spent_in]}
        print(f"\n{a}: balance {ai['balance']}, txs {ai['txApperances']}")
        for t in spent_in:
            print(f"  spent {utc(t['time'])} in {t['txid']} ({len(t['vin'])} inputs) -> "
                  f"{[(o['scriptPubKey'].get('addresses'), o['value']) for o in t['vout']]}")
    sweeps = {x for v in follow.values() for x in v["spent_by"]}
    sweep_info = []
    for s in sweeps:
        t = fetch(f"{INSIGHT}/tx/{s}")
        srcs = [i.get("addr") for i in t["vin"]]
        sweep_info.append({"txid": s, "time_utc": utc(t["time"]), "block": t.get("blockheight"),
                           "inputs": len(srcs), "distinct_input_addresses": len(set(srcs)),
                           "outputs": [(o["scriptPubKey"].get("addresses"), o["value"]) for o in t["vout"]]})
        print(f"\nsweep {s}: {len(srcs)} inputs from {len(set(srcs))} addresses -> "
              f"{sweep_info[-1]['outputs']}")
    hot = fetch(f"{INSIGHT}/addr/{DASH_PLATFORM_HOT}/?noTxList=1", cache=False)
    recent = fetch(f"{INSIGHT}/txs/?address={DASH_PLATFORM_HOT}&pageNum=0", cache=False)["txs"]
    shape = collections.Counter((len(t["vin"]), len(t["vout"])) for t in recent)
    print(f"\n{DASH_PLATFORM_HOT}: {hot['txApperances']} txs, total received {hot['totalReceived']} DASH; "
          f"recent tx shapes (inputs, outputs): {shape.most_common(3)}")

    net_platform = sum(v for (_, _, a), v in ext_out.items() if a in DASH_DEPOSIT_ADDRS) - \
        sum(v for *_, src, v in ext_in if DASH_PLATFORM_HOT in src)
    to_stuffer = sum(v for (_, _, a), v in ext_out.items() if a == DASH_STUFFER)
    print(f"\nnet sent to the platform (deposits - withdrawal): {net_platform / 1e8:.8f} DASH")
    print(f"sent to the stuffing address: {to_stuffer / 1e8:.8f} DASH")
    write_json("dash_fund_flows.json", {
        "address": DASH_EXPLOITER, "categories_sat": dict(cat), "fees_sat": fees,
        "reconciled_balance_sat": bal, "external_funding": ext_in,
        "external_outputs": [[tm, txid, a, v] for (tm, txid, a), v in sorted(ext_out.items())],
        "deposit_addresses": follow, "sweeps": sweep_info,
        "platform_hot_wallet": {"address": DASH_PLATFORM_HOT, "tx_count": hot["txApperances"],
                                "total_received": hot["totalReceived"]},
        "net_to_platform_sat": net_platform, "to_stuffer_sat": to_stuffer})


if __name__ == "__main__":
    main()
