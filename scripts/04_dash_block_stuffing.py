#!/usr/bin/env python3
"""Measure the DASH block stuffing on 2026-12-18 and attribute it.

1. Block sizes for the day (Insight /blocks?blockDate=).
2. The stuffing address: who funded it, what it did, what is left.
3. Fee rate of the stuffing transactions vs. MAYAChain's own payouts.
"""

import collections
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (DASH_EXPLOITER, DASH_STUFFER, DASH_VAULTS, INSIGHT, dash_memo,  # noqa: E402
                    fetch, header, insight_multi_txs, sats, utc, write_csv, write_json)

DAY = "2026-12-18"
WINDOW = (2590775, 2590852)
SAMPLE_PAGES = [0, 1, 50, 100, 200, 300, 400, 500]


def main():
    header("04  DASH block stuffing on " + DAY)
    blocks = sorted(fetch(f"{INSIGHT}/blocks?blockDate={DAY}&limit=2000")["blocks"],
                    key=lambda b: b["height"])
    before = [b for b in blocks if b["height"] < WINDOW[0]]
    med_size = statistics.median(b["size"] for b in before)
    print(f"blocks on {DAY} (UTC): {len(blocks)}; median size before the attack "
          f"{med_size / 1e3:.0f} KB, max {max(b['size'] for b in before) / 1e3:.0f} KB; limit 2 MB")
    rows, full_run, best_run, best_start, run_start = [], 0, 0, None, None
    for b in blocks:
        if not WINDOW[0] <= b["height"] <= WINDOW[1]:
            continue
        pct = b["size"] / 2e6 * 100
        rows.append([b["height"], utc(b["time"]), b["txlength"], b["size"], f"{pct:.1f}"])
        if pct >= 99:
            if full_run == 0:
                run_start = b
            full_run += 1
            if full_run > best_run:
                best_run, best_start, best_end = full_run, run_start, b
        else:
            full_run = 0
        print(f"  {b['height']} {utc(b['time'])} txs {b['txlength']:5d} {b['size'] / 1e3:7.0f} KB "
              f"{'#' * int(pct / 2.5)}")
    print(f"longest run of full blocks: {best_run} "
          f"({best_start['height']}..{best_end['height']}, "
          f"{utc(best_start['time'])} .. {utc(best_end['time'])} UTC)")
    write_csv("dash_blocks_2026-12-18.csv", ["height", "time_utc", "tx_count", "size_bytes", "pct_of_2MB"], rows)

    # The stuffing address.
    info = fetch(f"{INSIGHT}/addr/{DASH_STUFFER}/?noTxList=1")
    first = fetch(f"{INSIGHT}/txs/?address={DASH_STUFFER}&pageNum=0")
    pages = int(first["pagesTotal"])
    sample = sorted(set([p for p in SAMPLE_PAGES if p < pages] + [pages - 2, pages - 1]))
    ext_in, ext_out, shapes, fee_rates, times = [], [], collections.Counter(), [], []
    for p in sample:
        for t in fetch(f"{INSIGHT}/txs/?address={DASH_STUFFER}&pageNum={p}")["txs"]:
            src = {i.get("addr") for i in t["vin"]}
            times.append(t.get("time", 0))
            if DASH_STUFFER not in src:
                ext_in.append((utc(t["time"]), t["txid"], sorted(src),
                               sum(sats(o["value"]) for o in t["vout"]
                                   if DASH_STUFFER in (o["scriptPubKey"].get("addresses") or []))))
            else:
                for o in t["vout"]:
                    for a in o["scriptPubKey"].get("addresses") or []:
                        if a != DASH_STUFFER:
                            ext_out.append((t["txid"], a, o["value"]))
                shapes[(len(t["vin"]), len(t["vout"]))] += 1
                if t.get("size"):
                    fee_rates.append(float(t["fees"]) * 1e8 / t["size"])
    utxos = fetch(f"{INSIGHT}/addr/{DASH_STUFFER}/utxo")
    left = sum(sats(u["amount"]) for u in utxos)
    print(f"\nstuffing address {DASH_STUFFER}")
    print(f"  transactions: {info['txApperances']} ({pages} pages; sampled {len(sample)} pages)")
    print(f"  activity in sample: {utc(min(times))} .. {utc(max(times))} UTC")
    print(f"  external funding seen: {[(a, b, c, d / 1e8) for a, b, c, d in ext_in]}")
    print(f"  outputs to other addresses in sample: {len(ext_out)}")
    print(f"  common shapes (inputs, outputs): {shapes.most_common(4)}")
    print(f"  fee rate of its transactions: median {statistics.median(fee_rates):.2f} duffs/byte")
    funded = sum(d for *_, d in ext_in)
    print(f"  remaining: {len(utxos)} UTXOs = {left / 1e8:.8f} DASH; "
          f"consumed (funded - remaining) = {(funded - left) / 1e8:.8f} DASH")
    funder_ok = all(DASH_EXPLOITER in s for _, _, s, _ in ext_in)
    print(f"  only funder is the exploiting address: {funder_ok}")

    # MAYAChain payouts on the day, for comparison.
    txs, _ = insight_multi_txs(list(DASH_VAULTS))
    maya_rates = []
    for t in txs.values():
        if not ({i.get("addr") for i in t["vin"]} & set(DASH_VAULTS)):
            continue
        m = (dash_memo(t) or "").upper()
        if utc(t.get("time", 0)).startswith(DAY) and m.startswith(("OUT:", "REFUND:")) and t.get("size"):
            maya_rates.append((utc(t["time"]), t["txid"], t["size"], float(t["fees"]) * 1e8 / t["size"]))
    maya_rates.sort()
    print(f"\nMAYAChain DASH payouts on {DAY}: {len(maya_rates)}; fee rate median "
          f"{statistics.median(r for *_, r in maya_rates):.2f} duffs/byte "
          f"(min {min(r for *_, r in maya_rates):.2f}, max {max(r for *_, r in maya_rates):.2f})")
    write_csv("dash_fee_rates.csv", ["time_utc", "txid", "size_bytes", "duffs_per_byte"],
              [[a, b, c, f"{d:.2f}"] for a, b, c, d in maya_rates])
    write_json("dash_block_stuffing.json", {
        "median_block_bytes_before": med_size,
        "longest_full_run": {"blocks": best_run, "from": best_start["height"], "to": best_end["height"],
                             "from_utc": utc(best_start["time"]), "to_utc": utc(best_end["time"])},
        "stuffer": {"address": DASH_STUFFER, "tx_count": info["txApperances"], "pages": pages,
                    "sampled_pages": sample, "external_funding": ext_in,
                    "outputs_to_others_in_sample": len(ext_out),
                    "remaining_utxos": len(utxos), "remaining_sat": left,
                    "consumed_sat": funded - left,
                    "median_fee_rate_duffs_per_byte": statistics.median(fee_rates)},
        "maya_payout_fee_rate_median": statistics.median(r for *_, r in maya_rates)})


if __name__ == "__main__":
    main()
