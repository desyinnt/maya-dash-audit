#!/usr/bin/env python3
"""Show how MAYAChain scheduled, rescheduled and then slashed the DASH refund.

Reads the block events at the heights where the refund for inbound
AACCBA1D… was scheduled (19771267), moved to another vault every
SigningTransactionPeriod (19771573, 19771873) and finally observed three
times (19771928).
"""

import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (DASH_TRIPLE_INHASH, MAYANODE, TENDERMINT, VAULTS, fetch,  # noqa: E402
                    header, tendermint_events, write_json)

HEIGHTS = [19771267, 19771573, 19771873, 19771928]


def vault_name(pub):
    for k, v in VAULTS.items():
        if v["pubkey"] == pub:
            return k
    return pub[-10:] if pub else ""


def main():
    header("03  MAYAChain events for the DASH refund of " + DASH_TRIPLE_INHASH[:12] + "…")
    out = {"inbound": DASH_TRIPLE_INHASH, "heights": {}}
    for h in HEIGHTS:
        t = fetch(f"{TENDERMINT}/block?height={h}")["result"]["block"]["header"]["time"]
        ev = tendermint_events(h)
        rel = []
        for typ, a in ev:
            blob = " ".join(a.values()).upper()
            if DASH_TRIPLE_INHASH in blob or typ in ("slash", "set_mimir"):
                rel.append({"type": typ, **a})
        sl = [a for typ, a in ev if typ == "slash_liquidity"]
        nz = [a for a in sl if a.get("lp_units", "0") != "0"]
        out["heights"][h] = {"time": t, "events": rel,
                             "slash_liquidity_total": len(sl), "slash_liquidity_nonzero": len(nz),
                             "slash_liquidity_bond_addresses": len({a.get("bond_address") for a in nz})}
        print(f"\nheight {h}  {t}")
        for e in rel:
            if e["type"] == "scheduled_outbound":
                print(f"  scheduled_outbound -> vault …{vault_name(e.get('vault_pub_key'))} "
                      f"{e.get('coin_amount')} {e.get('coin_asset')} memo {e.get('memo', '')[:24]}…")
            elif e["type"] == "refund":
                print(f"  refund reason: {e.get('reason')}")
            elif e["type"] in ("outbound", "security"):
                print(f"  {e['type']:9s} id {e.get('id', '')[:16]}… from {e.get('from')} "
                      f"{e.get('coin')} {e.get('msg', '')[:40]}")
            elif e["type"] in ("slash", "set_mimir"):
                print(f"  {e['type']:9s} {dict((k, v) for k, v in e.items() if k != 'type')}")
        if nz:
            print(f"  slash_liquidity: {len(nz)} non-zero events across "
                  f"{out['heights'][h]['slash_liquidity_bond_addresses']} bond addresses "
                  f"(pools: {dict(collections.Counter(a['asset'] for a in nz))})")

    d = fetch(f"{MAYANODE}/mayachain/tx/details/{DASH_TRIPLE_INHASH}")
    out["tx_details"] = {"planned_actions": len(d.get("actions") or []),
                         "out_txs": [x.get("id") for x in d.get("out_txs") or []],
                         "outbound_height": d.get("outbound_height"),
                         "finalised_height": d.get("finalised_height")}
    print(f"\n/mayachain/tx/details: {out['tx_details']['planned_actions']} planned action(s), "
          f"{len(out['tx_details']['out_txs'])} out_txs")
    write_json("maya_reschedule_events.json", out)


if __name__ == "__main__":
    main()
