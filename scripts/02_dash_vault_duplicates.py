#!/usr/bin/env python3
"""Find DASH vault payouts that were paid more than once.

Pulls every transaction of the three Asgard DASH addresses from Insight,
reads the OUT:/REFUND: memo of each vault spend, and groups payments by the
inbound hash they settle. Also reconciles the exploiting address's deposits
against the refunds it received.
"""

import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (DASH_EXPLOITER, DASH_VAULTS, dash_memo, header,  # noqa: E402
                    insight_multi_txs, sats, utc, write_csv, write_json)


def main():
    header("02  DASH vault payouts paid more than once")
    txs, total = insight_multi_txs(list(DASH_VAULTS))
    print(f"vault transactions: {len(txs)} (Insight totalItems {total})")
    times = [t.get("time", 0) for t in txs.values() if t.get("time")]
    print(f"range: {utc(min(times))} .. {utc(max(times))} UTC")

    spends = []
    for t in txs.values():
        src = {i.get("addr") for i in t["vin"]}
        vaults = sorted(DASH_VAULTS[a] for a in src if a in DASH_VAULTS)
        if not vaults:
            continue
        pays = [(a, sats(o["value"])) for o in t["vout"]
                for a in o["scriptPubKey"].get("addresses") or [] if a not in src]
        spends.append({"txid": t["txid"], "time": t.get("time", 0), "block": t.get("blockheight"),
                       "vault": "+".join(vaults), "memo": dash_memo(t) or "", "pays": pays,
                       "fee": t.get("fees"), "size": t.get("size")})
    spends.sort(key=lambda s: s["time"])
    kinds = collections.Counter((s["memo"].split(":")[0] or "NONE").upper() for s in spends)
    print("vault spends by memo type:", dict(kinds))

    by_in = collections.defaultdict(list)
    for s in spends:
        if s["memo"].upper().startswith(("OUT:", "REFUND:")):
            by_in[s["memo"].split(":", 1)[1].upper()].append(s)
    dups = {k: v for k, v in by_in.items() if len(v) > 1}
    print(f"distinct orders paid: {len(by_in)}; paid more than once: {len(dups)}")
    for k, v in dups.items():
        print(f"  inbound {k}")
        for s in v:
            print(f"    {utc(s['time'])} block {s['block']} vault …{s['vault']} {s['txid']} "
                  f"{[(a, x / 1e8) for a, x in s['pays']]}")

    write_csv("dash_vault_payouts.csv",
              ["time_utc", "block", "vault", "txid", "memo", "recipients", "fee_dash", "size_bytes"],
              [[utc(s["time"]), s["block"], s["vault"], s["txid"], s["memo"],
                ";".join(f"{a}:{x / 1e8:.8f}" for a, x in s["pays"]), s["fee"], s["size"]]
               for s in spends])

    # Deposits from the exploiting address and the refunds they triggered.
    deposits = sorted((t for t in txs.values()
                       if DASH_EXPLOITER in {i.get("addr") for i in t["vin"]}
                       and not ({i.get("addr") for i in t["vin"]} & set(DASH_VAULTS))),
                      key=lambda t: t["time"])
    rows, d_in, r_out, n_ref = [], 0, 0, 0
    for t in deposits:
        amount = sum(sats(o["value"]) for o in t["vout"]
                     if set(o["scriptPubKey"].get("addresses") or []) & set(DASH_VAULTS))
        d_in += amount
        refunds = by_in.get(t["txid"].upper(), [])
        if not refunds:
            rows.append([utc(t["time"]), t["txid"], f"{amount / 1e8:.8f}", "", "", "", "", 0])
        for s in refunds:
            got = sum(x for a, x in s["pays"] if a == DASH_EXPLOITER)
            r_out += got
            n_ref += 1
            rows.append([utc(t["time"]), t["txid"], f"{amount / 1e8:.8f}", utc(s["time"]), s["txid"],
                         f"{got / 1e8:.8f}", s["vault"], len(refunds)])
    print(f"exploiting address: {len(deposits)} deposits = {d_in / 1e8:.8f} DASH; "
          f"{n_ref} refunds = {r_out / 1e8:.8f} DASH; excess {(r_out - d_in) / 1e8:.8f} DASH")
    write_csv("dash_exploiter_deposits_refunds.csv",
              ["deposit_time_utc", "deposit_txid", "deposit_dash", "refund_time_utc", "refund_txid",
               "refund_dash", "paying_vault", "payments_for_deposit"], rows)
    write_json("dash_duplicates.json", {
        "vault_tx_count": len(txs), "orders_paid": len(by_in),
        "duplicates": {k: [{"txid": s["txid"], "time_utc": utc(s["time"]), "block": s["block"],
                            "vault": s["vault"], "pays": s["pays"]} for s in v] for k, v in dups.items()},
        "exploiter": {"deposits": len(deposits), "deposited_sat": d_in, "refunds": n_ref,
                      "refunded_sat": r_out, "excess_sat": r_out - d_in}})


if __name__ == "__main__":
    main()
