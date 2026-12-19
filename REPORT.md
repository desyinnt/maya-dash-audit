# MAYAChain DASH: one refund paid three times under block stuffing (18 December 2026)

| | |
|---|---|
| Type | Independent incident analysis and audit, from public data only |
| Networks | MAYAChain mainnet and Dash mainnet |
| Code reviewed | `gitlab.com/mayachain/mayanode`, branch `mainnet` @ `3e272e957` (v1.135.5) |
| Network version at time of writing | 1.135.4 (fix 1.135.6 not yet released) |
| Data snapshot | 2026-12-19 06:08 UTC |
| Times | **UTC** throughout (Vietnam time = UTC+7) |

Every figure and code excerpt here can be reproduced with the read-only scripts in [`scripts/`](scripts/). Their output is in [`evidence/`](evidence/). See [Appendix B](#appendix-b-reproducing-the-evidence).

---

## Contents

1. [Summary](#1-summary)
2. [How MAYAChain pays a DASH outbound](#2-how-mayachain-pays-a-dash-outbound)
3. [Timeline](#3-timeline)
4. [The three payments](#4-the-three-payments)
5. [Block stuffing, and who did it](#5-block-stuffing-and-who-did-it)
6. [Fund flow and exit](#6-fund-flow-and-exit)
7. [Net result and who bore the loss](#7-net-result-and-who-bore-the-loss)
8. [Root cause](#8-root-cause)
9. [The weakness has been public since 2020](#9-the-weakness-has-been-public-since-2020)
10. [Why it was never fixed](#10-why-it-was-never-fixed)
11. [Fix status](#11-fix-status)
12. [Other DASH-relevant observations from source review](#12-other-dash-relevant-observations-from-source-review)
13. [Recommendations](#13-recommendations)
14. [Limitations](#14-limitations)
- [Appendix A: Address and transaction index](#appendix-a-address-and-transaction-index)
- [Appendix B: Reproducing the evidence](#appendix-b-reproducing-the-evidence)
- [Appendix C: Source code excerpts](#appendix-c-source-code-excerpts)

---

## 1. Summary

On 18 December 2026 one DASH refund was paid by all three of MAYAChain's Asgard vaults.

| | |
|---|---|
| What the actor did | Filled Dash blocks to the 2 MB limit for about three hours, then sent memo-less deposits that MAYAChain must refund |
| What MAYAChain did | Could not see the refund confirm within 300 blocks, so it reassigned it to a second vault and then a third, without invalidating the copies already signed |
| Result | All three copies confirmed in the same Dash block once the stuffing stopped |
| Excess paid out | **324.46 DASH** (two extra refunds of 162.23068897 DASH) |
| Cost of the stuffing | **14.30 DASH** in fees |
| Actor's net | **+310.15 DASH ≈ +$9,090** |
| Where the money went | Back into the custodial platform the actor had withdrawn from (inferred from wallet behaviour) |
| Protocol response | Two honest vaults slashed; `HALTDASHCHAIN` set automatically by the slash threshold |

USD at the snapshot price in `evidence/maya_status.json`: DASH $29.30 (CoinGecko). MAYAChain's DASH pool is suspended and still quotes a stale $37.73.

**Root cause.** When an outbound is not observed within `SigningTransactionPeriod` (300 blocks, about 25 minutes), MAYAChain reassigns it to a **different** vault. The copy the first vault already signed stays valid, because Dash transactions do not expire. The late copy no longer matches the queue item, so the honest vault is slashed and the new copy is paid as well.

**This was known.** THORChain, of which MAYAChain is a fork, described this exact failure in a public issue in September 2020, and saw a customer paid twice on testnet in March 2021. A THORChain mainnet recurrence on BTC in September 2026 led to a fix that is still unmerged.

---

## 2. How MAYAChain pays a DASH outbound

References are to `mainnet` @ `3e272e957`.

1. A payout is a `TxOutItem` assigned to one Asgard vault, with an empty `OutHash`.
2. Every block, `SlasherVCUR.LackSigning` (`x/mayachain/manager_slasher_current.go:300`) looks for items scheduled `SigningTransactionPeriod` blocks ago (`constants/constants_v1.go:29`: 300; block time 5 s, `constants/constants.go:57`) that still have an empty `OutHash`.
3. Such an item is reassigned. The code deliberately picks another vault (`manager_slasher_current.go:636-640`: "increment rep to ensure a differ asgard is chosen"). The old item is marked with a blank hash (`:725`). Nothing stops a transaction the first vault has already signed.
4. `OutHash` is set only by `CommonOutboundTxHandler.handleV135` (`x/mayachain/handler_common_outbound.go:383`), when an observed payment matches the item, **including the vault that sent it** (`:474`).
5. A payment that matches no item is treated as theft (`:615`): a `missing tx out` security event, a slash of the vault's bond providers, and, above `PauseOnSlashThreshold`, an automatic chain halt (`manager_slasher_current.go:1230-1246`).
6. `MAXOUTBOUNDATTEMPTS` is 0 on mainnet (`constants_v1.go:35`), so an unmatched item is reassigned without limit.

[Appendix C](#appendix-c-source-code-excerpts) quotes the code for each of these steps.

Each vault signs a DASH payout with its own UTXOs. Copies from different vaults spend different inputs, so the Dash network sees no conflict between them. All of them can confirm.

---

## 3. Timeline

| Time (UTC) | Height | Event |
|---|---|---|
| 12:38:11 | DASH | Exploiting address `XqnEDW…` receives 177.2380908 DASH from `Xya6x…`, a high-volume wallet that behaves like a custodial platform's hot wallet |
| 12:43:24 | DASH | It sends 15 DASH, in 1,001 small outputs, to `XhxZLd…`, the stuffing address |
| 12:43 – 15:50 | DASH | `XhxZLd…` makes 5,185 transactions to itself |
| 12:53 | DASH 2590786 | First full (2 MB) Dash block. The day's median block before this was 9 KB |
| 12:53 – 14:45 | DASH | 27 memo-less deposits from `XqnEDW…` to the vault: 22 of about 1.6 DASH, then 5 of about 162.23 DASH. Each is refunded. The first 26 refunds are paid once |
| 14:33:46 – 15:47:03 | DASH 2590824–2590847 | **24 consecutive full blocks**, no gaps |
| 14:45:34 | DASH 2590826 | 27th deposit: 162.23071993 DASH, `aaccba1d…` |
| 14:45:53 | MAYA 19771267 | Refund scheduled to vault `…shjsm28zt8`, reason `memo can't be empty` |
| 15:15:18 | MAYA 19771573 | Not observed after 300 blocks: rescheduled to vault `…gw7sks62ev` |
| 15:44:02 | MAYA 19771873 | Rescheduled again to vault `…rgju0n3tcm` |
| 15:48:49 | DASH 2590848 | Block with 1,064 transactions. **All three refunds confirm in it** |
| 15:49:18 | MAYA 19771928 | Payment from `…rgju0n3tcm` matches. The other two raise `missing tx out`, two `slash` events of 162.23068897 DASH each hit the DASH pool, 90 `slash_liquidity` events hit 36 bond addresses, and `HALTDASHCHAIN` and `STOPFUNDYGGDRASIL` are set |
| 15:50:06 | DASH 2590849 | Last stuffing transaction. The block is 32 KB |
| 15:58 – 16:13 | DASH | 486.6 DASH sent to three single-use addresses (200, 268.6 and 18) |
| 21:39:05 | DASH 2590988 | Those three, with 10 other single-use addresses, are swept in one transaction into `Xya6x…`, the same wallet that funded the actor |

Sources: `evidence/dash_exploiter_deposits_refunds.csv`, `evidence/maya_reschedule_events.json`, `evidence/dash_blocks_2026-12-18.csv`, `evidence/dash_fund_flows.json`.

---

## 4. The three payments

| Vault | DASH address | Refund transaction | Matched by MAYAChain |
|---|---|---|---|
| `…shjsm28zt8` | `XoMukgFZVf2TnBvhhgWWg1eJJUdfHLWEpC` | `a8e0f3fb0be57d3ed19204cae96c0aab46655de1211e0d4d4cfa62f7a1021001` | No: slashed |
| `…gw7sks62ev` | `XoZKk1h2REdnyzaRaVp8qN9TqTTgruez7f` | `6654d37fcca0e9309c7adf359bdfa584092abe1bec3bc69e936e24571c638efd` | No: slashed |
| `…rgju0n3tcm` | `XpQNXh3LriWwPiVUKnJzE9HdXTQdoHCApH` | `6ab3071d85f46fec68d9cfb6514c92b7cf0ec3517be1d1e421dbd301f1db2aa3` | Yes |

Each pays 162.23068897 DASH to `XqnEDWLuCvJkUkgXdKq7neCF2dBLErXMJv`, with memo `REFUND:AACCBA1D…F745`. `/mayachain/tx/details` for the inbound lists one planned action and three `out_txs`.

Across all 712 transactions of the three vaults since 15 November 2026, this is the only order paid more than once (`evidence/dash_duplicates.json`). An earlier Midgard scan of 3,991 DASH actions back to 31 October 2025 (not part of the scripts) also found no other.

---

## 5. Block stuffing, and who did it

**Attribution.** The stuffing address `XhxZLdMnZPwT5x5jjENJ9iVSf6nYWNXfKN` has exactly one external funding transaction: 15 DASH from the exploiting address at 12:43:24 (`337a9ea0…`). In 10 sampled pages of its history, none of its transactions pays any other address. Its typical transactions spend 1 input to 240 outputs, 240 inputs to 1 output, or 250 to 250, all back to itself.

**Fee rate.** The stuffing transactions pay **10.0 duffs/byte**. MAYAChain's own DASH payouts that day paid a median of **7.11 duffs/byte** (min 3.31, max 7.38; `evidence/dash_fee_rates.csv`). Miners fill blocks by fee rate, so once the stuffing backlog exceeded block capacity the refunds were outbid by about 40 %. The reassigned copies kept the same rate and were outbid too.

**Effect.** Blocks went from a 9 KB median to the 2 MB limit at 12:53. From 14:33:46 to 15:47:03 there were 24 consecutive full blocks. That span covers the scheduling of the 27th refund at 14:45:53 and both reassignments. When the stuffing stopped, the backlog, including all three copies, confirmed in block 2590848.

**Cost.** The stuffing address still holds 15,352 dust UTXOs worth 0.69523450 DASH. The other **14.30476550 DASH (≈ $419)** was spent on fees: about three hours of full Dash blocks.

**Probing.** The first 26 refunds were paid once. Before 14:33 they still confirmed, sometimes inside full blocks, so block space at their fee rate was not yet exhausted. The 27th deposit came 11 minutes into the unbroken run. The pattern is consistent with testing whether refunds could be held back, but intent cannot be established from chain data.

---

## 6. Fund flow and exit

Reconciliation of the exploiting address (`evidence/dash_fund_flows.json`) balances to the duff:

| Flow | DASH |
|---|---|
| Received from `Xya6x…` | 177.23809080 |
| Deposited to MAYAChain vaults (27 deposits) | −846.35414925 |
| Refunds received (29 payments) | +1,170.81469136 |
| Sent to the stuffing address | −15.00000000 |
| Sent to three deposit addresses | −486.60000000 |
| Own fees | −0.00661495 |
| Remaining balance | 0.09201796 |

`Xya6xXcH1ovznUoQrQnVwN6BGGLeaPoykE` has about 820 transactions and has received about 271,000 DASH. Its recent transactions are almost all one input to two outputs (a payment plus change back to itself), plus periodic sweeps of many single-use addresses. That is how a custodial platform's hot wallet behaves.

The actor withdrew from it at 12:38 and deposited back to it through three single-use addresses, which the platform swept at 21:39 together with ten other customers' deposits. **On chain, the actor has exited. The funds are now in that platform's books.** We do not know which platform it is. Its records for withdrawal `6ebb553e…` and deposits `de23ddfc…`, `09003696…` and `5348a952…` would identify the account.

---

## 7. Net result and who bore the loss

| | DASH | USD at $29.30 |
|---|---|---|
| Excess refunds from MAYAChain | +324.46054211 | ≈ +9,507 |
| Spent on block stuffing | −14.30476550 | ≈ −419 |
| Own fees | −0.00661495 | — |
| **Net** | **+310.14916166** | **≈ +9,087** |

Check: 309.36190920 net deposited to the platform, plus 0.09201796 and 0.69523450 left in the two addresses, equals 310.14916166.

On MAYAChain's side, the two extra refunds were charged to the DASH pool by the two `slash` events at height 19771928, and the bond providers of the two vaults were slashed through 90 `slash_liquidity` events. **Those two vaults had been assigned the refund by MAYAChain itself.** After the slash, MAYAChain's vault records (`evidence/maya_status.json`) agree with the on-chain vault balances (checked via Insight) to within 0.0003 DASH.

---

## 8. Root cause

Two conditions combined:

1. **The refund was not observed within 300 blocks.** MAYAChain's fix MR (!934) attributes this to block stuffing keeping the refund unconfirmed. It also lists late broadcasts (no RPC timeouts on BTC and DASH) as a path to the same state. Why MAYAChain's mempool-stage observation, introduced in 2020 for exactly this case, did not close the item was not determined here.
2. **Reassignment to a different vault while the first signed copy was still valid.** The first copy was neither double-spent by its own vault nor fee-bumped. Once reassigned, it could no longer match (`handler_common_outbound.go:452` and `:474`, [Appendix C.6](#c6-a-late-copy-from-the-old-vault-can-match-nothing)), so it was treated as theft.

The slash did not prevent the duplicate. It moved the loss onto honest bond providers and halted the chain.

MAYAChain's own code records a related residual window in the recovery-swap path (`manager_slasher_current.go:467`, "KNOWN RESIDUAL (double-spend race)").

---

## 9. The weakness has been public since 2020

Generated by `scripts/06_repo_timeline.py` (`evidence/repo_timeline.csv`):

| Date | Reference | What it says | State |
|---|---|---|---|
| 2020-09-26 | thornode #631 | "asgard will pick it up and send it again, which is double spending, customer get double paid, network lost money, or the node operator get slashed". Flags slow-confirming chains as the trigger | Closed 2020-10-05 |
| 2020-09-28 | thornode !1238 | Fix: treat an outbound as complete once 2/3 of nodes see it in the mempool | Merged |
| 2021-03-30 | thornode #860 | Testnet: an outbound stuck in the mempool for 300 blocks was rescheduled, then confirmed. "customer get paid twice", 23.77 USDT lost. Fix: mark the old item with a blank hash, "thus … the yggdrasil node will be slashed" | Closed |
| 2026-04-14 | thornode #2846 | A late payment from the previously assigned vault is slashed after reassignment (chainnet) | Open |
| 2026-09-25 | thornode !5128 | SOL durable-nonce outbounds: "LackSigning keeps a durable outbound on its vault while an old copy could still land" | Merged 2026-09-30 |
| 2026-09-27 | thornode #3365 | BTC mainnet: a stale copy from the previous vault confirmed after reschedule. 113,547.27 RUNE slashed, BTC auto-halted, "double-pay risk on unhalt" | Open |
| 2026-09-30 | thornode !5156 | Fix for #3365: accept an exact payment from a previously assigned vault; watch and prove invalidation of UTXO payouts | Open, unmerged |
| 2026-11-27 | thornode !5428 | "A stale receipt could cause a rescheduled outbound to be paid twice" | Merged 2026-12-16 |
| 2026-12-18 | mayanode !934 / !935 | MAYAChain 1.135.6: keep outbounds on their vault, re-check before broadcast, incident migration | Open |
| 2026-12-18 | thornode !5505 | Follow-up to !5156: prefer the assigned vault, exclude reverted outbounds in LackSigning | Open |

The same developers (`ahdzib`, `zlyzol`) author much of this work in both repositories.

No public MAYAChain issue or merge request before the incident mentions any of the actor's addresses in Appendix A (titles and descriptions searched; comments require login and were not searched).

---

## 10. Why it was never fixed

**Documented decisions** (from the issues above):

- **2020 (#631):** the fix was to finalise outbounds at mempool stage. That covers a slow-confirming payout that nodes see in time. It does nothing for a payout that is signed but not seen in time, and the 300-block reassignment remained as a liveness fallback. The author notes: "I can't remember exactly why we did this originally, but I think we were thinking node operator might go offline."
- **2021 (#860):** the fix was bookkeeping. The old item is marked with a blank hash, and if the old copy lands, "the yggdrasil node will be slashed". The duplicate payment itself was accepted, with the slow node's bond covering the loss.

**Our analysis** (inference, not stated in the sources):

1. **Liveness trade-off.** Reassignment exists so that payouts do not stall when a vault's signers are offline. Keeping an item on its vault needs exceptions, for example for retiring vaults. 1.135.6 adds exactly such an exception.
2. **The insurance assumption expired.** In 2021 a late copy came from a single node's Yggdrasil vault, and slashing that node was targeted. Payouts now come from shared Asgard vaults, so a late copy comes from dozens of honest nodes. Here, the actor, not a slow node, controlled the timing.
3. **A real fix is hard.** Safe reassignment needs proof that the old copy can never confirm. On UTXO chains that means proving one of its inputs was spent elsewhere. That is what thornode !5156 builds. It is consensus-breaking and needs a coordinated release.
4. **It looked rare and cheap.** The 2021 case cost 23 USDT on testnet. The 2026 BTC case paid the user only once. This incident shows that on a low-fee chain like Dash, an hour of full blocks costs a few hundred dollars, which turns an occasional accident into a profitable attack.

---

## 11. Fix status

**MAYAChain 1.135.6 (!934 mainnet, !935 develop)**, DASH-relevant parts as described in the MR:

- LackSigning keeps an unsigned outbound on its own Active vault at any age. Retiring vaults get 24 signing periods. Gas is refreshed; MaxGas is never lowered, so a late copy the vault already signed still matches.
- Bifrost re-checks that the outbound is still assigned, at entry and again right before every broadcast, and fails closed.
- An attempt that finishes after its deadline stores the signed bytes instead of broadcasting. A node never co-signs a different payment for the same outbound.
- RPC timeouts for BTC and DASH. A timed-out DASH request is not resent.
- A bad transaction is dropped from an observation batch individually; a code-6 rejection triggers a per-transaction resend.

At the time of writing the network runs 1.135.4, DASH signing is halted (`HALTSIGNINGDASH=1`, `HALTDASHCHAIN=19771928`), and churning is halted (`evidence/maya_status.json`).

**THORChain:** the equivalent UTXO fix (!5156, follow-up !5505) is open.

---

## 12. Other DASH-relevant observations from source review

From a read-only review of `mainnet` and `develop` on 2026-12-18, before this incident was analysed. **[V]** = code read by the author. **[R]** = lead from an assisting reviewer, not independently confirmed.

| Observation | Status vs. 1.135.6 |
|---|---|
| **Scan-health window exceeds the reschedule window** [V]. `updateScanHealth` (`bifrost/blockscanner/blockscanner.go:506-509`) treats a scanner as healthy while its lag is under `max_healthy_lag`, which is 30 minutes (`config/default.yaml:139`), against a 25-minute reschedule window. A node can pass the signer's health gate before it has scanned the first payout | Not mentioned in !934 |
| **ABCI code 6 treated as delivered** [V]. `bifrost/mayaclient/broadcast.go:123-126` drops a rejected observation batch as if sent, losing every observation in it | Addressed: per-transaction resend |
| **Asgard address lookup failure skips a vault spend** [V for BTC, R for DASH]. On a failed lookup the BTC client returns an error instead of using its cache, and the block is not revisited. DASH is reported to have the same shape (`dash/client.go:448-451`, `:750-753`) | Not mentioned for the scanner |
| **ChainLock stalls** [R]. The DASH scanner height follows `getbestchainlock` (`dash/client.go:333-342`); a stall longer than 300 MAYA blocks would leave a mined payout unobserved while the scanner still reports healthy | Not mentioned |
| **Reschedule ignores chain halts** [V]. `LackSigning` checks `IsChainHalted` only for Yggdrasil slash points (`manager_slasher_current.go:385`) | Indirectly: no cross-vault re-pay |

---

## 13. Recommendations

**MAYAChain**

1. Release 1.135.6 before DASH signing resumes. Before un-halting, reconcile every queued DASH outbound against the on-chain history and mempool of **all** vaults for the same memo.
2. Review the slashes at height 19771928. Both slashed vaults had been assigned the refund by the network.
3. Pass the exit evidence to the platform behind `Xya6x…`: withdrawal `6ebb553e…` and deposits `de23ddfc…`, `09003696…`, `5348a952…`.
4. Add a fee-bump path for DASH outbounds that stay unconfirmed, for example child-pays-for-parent from the same vault's change output, instead of reassigning them to another vault.
5. Raise the outbound fee rate when blocks are full. A fixed rate below the market makes holding a refund back cheap.
6. Set `max_healthy_lag` below `SigningTransactionPeriod × block time`.

**THORChain and other forks with UTXO chains**

7. Adopt the rule already merged for SOL in thornode !5128: do not reassign while an old copy could still land. Merge or replace !5156/!5505.

**General**

8. A reassignment must never create a second valid payment while the first can still confirm. Slashing does not prevent the loss; it relocates it.

---

## 14. Limitations

- Read-only analysis of public APIs: Mayanode, Midgard, Tendermint RPC, Insight (Dash), GitLab, CoinGecko. No transaction was created or broadcast. No exploit was run, and nothing was tested against any network.
- "Custodial platform" for `Xya6x…` is inferred from wallet behaviour. The platform is not identified.
- Intent and identity are not established. This report makes no claim about who controls any address.
- The stuffing address's history was sampled (10 of 519 pages), not crawled in full. The fee total relies on its having a single funder, which is the case in the pages sampled.
- Only the three current Asgard vaults were scanned, back to 15 November 2026. Retired vaults were not.
- Fix descriptions are quoted from the merge requests, not from reviewing the new code.
- USD values move with prices; amounts in DASH are exact.

---

## Appendix A: Address and transaction index

**MAYAChain Asgard vaults**

| Vault | Public key | DASH address |
|---|---|---|
| `…rgju0n3tcm` | `mayapub1addwnpepqtlu5fw4kfy263rvhlxe8gjfqtgymjd0avtscrekcdfyarh8qrgju0n3tcm` | `XpQNXh3LriWwPiVUKnJzE9HdXTQdoHCApH` |
| `…shjsm28zt8` | `mayapub1addwnpepqg23aru50fek4rkyxzh6dnxesw2fl4jjl3vuz3r6ytqffrv79shjsm28zt8` | `XoMukgFZVf2TnBvhhgWWg1eJJUdfHLWEpC` |
| `…gw7sks62ev` | `mayapub1addwnpepqwfr3pv4lta4p9vk8v9348tqzlxxt0fvdfm3lupgfp8wl7n6zgw7sks62ev` | `XoZKk1h2REdnyzaRaVp8qN9TqTTgruez7f` |

**Actor and flows**

| Role | Address / transaction |
|---|---|
| Exploiting address | `XqnEDWLuCvJkUkgXdKq7neCF2dBLErXMJv` |
| Funding (from `Xya6x…`) | `6ebb553e42913cbb9cb111235188b7aef7209210caf1fedfb4572fea135737d8` |
| Stuffing address | `XhxZLdMnZPwT5x5jjENJ9iVSf6nYWNXfKN` |
| Stuffing funding | `337a9ea04e276c3ea42aea682fd30540edbc44de77327e0f06319612167d3b69` |
| Triple-refunded deposit | `aaccba1d3a6f23a524135004447c8e55ccc64988369123d2da8978b67786f745` |
| Refunds | See [section 4](#4-the-three-payments) |
| Exit deposit 1 | `de23ddfc6cb78ad96684ac9de0e9670b0c5ecb8644cf0c20b8f47f8ceb25f7be` → `XoHD1WJgfZB27VJ9668svZXnw7rLX7dizh` (200 DASH) |
| Exit deposit 2 | `090036969534620d48233b0d01be8431dbb5ad731c01f7330b13d8df5373110f` → `XbqYBziHsXKLHSzc1p6C721gHSL3LH5EEE` (268.6 DASH) |
| Exit deposit 3 | `5348a9523acbc1ec535b5ac2595b521e4a08471ad3b554d70b93e969df7e3bab` → `XwrJQVuh4urLe48ja34wgTo7cgwNGWdxnN` (18 DASH) |
| Platform sweep | `5cb54419af1243e7e6b6927042abdecbe1aad4e7ea7cb463af6e752afe3ee1af` → `Xya6xXcH1ovznUoQrQnVwN6BGGLeaPoykE` |
| All 27 deposits and 29 refunds | `evidence/dash_exploiter_deposits_refunds.csv` |

**MAYAChain heights**: 19771267 (scheduled), 19771573 and 19771873 (rescheduled), 19771928 (observed, slashed, halted).

---

## Appendix B: Reproducing the evidence

Requirements: Python 3.8 or later, standard library only, and internet access.

```bash
./scripts/run_all.sh
```

| Script | Produces |
|---|---|
| `01_maya_status.py` | Version, DASH halts, vault DASH balances, DASH price → `maya_status.json` |
| `02_dash_vault_duplicates.py` | Every DASH vault payout and the duplicates; deposits vs. refunds of the exploiting address |
| `03_maya_reschedule_events.py` | MAYAChain block events at the four heights |
| `04_dash_block_stuffing.py` | Block sizes, stuffing-address attribution and cost, fee rates |
| `05_dash_fund_flows.py` | Reconciliation of the exploiting address and its exit |
| `06_repo_timeline.py` | The public issue and merge request timeline |
| `07_source_excerpts.py` | The MAYAChain source lines quoted in Appendix C, fetched at the reviewed commit |

Responses are cached in `cache/`; set `AUDIT_NO_CACHE=1` to refetch. Live state (status, balances, price) is always refetched, so the price will differ from this report on a later run.

---

## Appendix C: Source code excerpts

Quoted from `gitlab.com/mayachain/mayanode`, branch `mainnet`, commit [`3e272e957`](https://gitlab.com/mayachain/mayanode/-/tree/3e272e957ce656133bf38946affdfa8ec2ff84d0) (v1.135.5). Indentation is reduced; the code is otherwise unchanged, and `// …` marks omitted lines. `scripts/07_source_excerpts.py` downloads the files at this commit and prints the same line ranges with line numbers (`evidence/source_excerpts.txt`).

The excerpts follow the path the DASH refund took.

### C.1 The two constants

[`constants/constants_v1.go:29`](https://gitlab.com/mayachain/mayanode/-/blob/3e272e957ce656133bf38946affdfa8ec2ff84d0/constants/constants_v1.go#L29), [`:35`](https://gitlab.com/mayachain/mayanode/-/blob/3e272e957ce656133bf38946affdfa8ec2ff84d0/constants/constants_v1.go#L35)

```go
SigningTransactionPeriod:           300,              // how many blocks before a request to sign a tx by yggdrasil pool, is counted as delinquent.
// …
MaxOutboundAttempts:                0,                // maximum retries to reschedule a transaction
```

300 blocks at 5 s is about 25 minutes. The comment still describes the Yggdrasil era (see [section 10](#10-why-it-was-never-fixed)). With `MaxOutboundAttempts` at 0 there is no limit on reassignments.

### C.2 LackSigning looks at the outbounds scheduled 300 blocks ago, every block

[`x/mayachain/manager_slasher_current.go:300-313`](https://gitlab.com/mayachain/mayanode/-/blob/3e272e957ce656133bf38946affdfa8ec2ff84d0/x/mayachain/manager_slasher_current.go#L300-313)

```go
func (s *SlasherVCUR) LackSigning(ctx cosmos.Context, mgr Manager) error {
	signingTransPeriod := mgr.Keeper().GetConfigInt64(ctx, constants.SigningTransactionPeriod)
	if ctx.BlockHeight() < signingTransPeriod {
		return nil
	}
	target := ctx.BlockHeight() - signingTransPeriod
	from := target
	last, found := s.keeper.GetLackSigningHeight(ctx)
	if found && last+1 < target {
		from = last + 1
	}
	var resultErr error
	for height := from; height <= target; height++ {
		if err := s.lackSigningAtHeight(ctx, mgr, height, signingTransPeriod); err != nil {
```

The refund was queued for height 19771273. At height 19771573, 300 blocks later, this loop reached it.

### C.3 Not yet observed means "needs a new vault"

[`:348`](https://gitlab.com/mayachain/mayanode/-/blob/3e272e957ce656133bf38946affdfa8ec2ff84d0/x/mayachain/manager_slasher_current.go#L348), [`:570`](https://gitlab.com/mayachain/mayanode/-/blob/3e272e957ce656133bf38946affdfa8ec2ff84d0/x/mayachain/manager_slasher_current.go#L570), [`:1579-1583`](https://gitlab.com/mayachain/mayanode/-/blob/3e272e957ce656133bf38946affdfa8ec2ff84d0/x/mayachain/manager_slasher_current.go#L1579-1583)

```go
if tx.OutHash.IsEmpty() {
	// …
	if !frozen && s.needsNewVault(ctx, mgr, vault, signingTransPeriod, voter.FinalisedHeight, tx) {
// …
func (s *SlasherVCUR) needsNewVault(ctx cosmos.Context, mgr Manager, vault Vault, signingTransPeriod, startHeight int64, tx TxOutItem) bool {
	outhashes := mgr.Keeper().GetObservedLink(ctx, tx.InHash)
	if len(outhashes) == 0 {
		return true
	}
```

The only test is whether any outbound has been observed for this inbound. A transaction that is signed and waiting in a stuffed mempool has not been observed, so it counts the same as one that was never signed.

### C.4 The new vault is deliberately a different one

[`:635-642`](https://gitlab.com/mayachain/mayanode/-/blob/3e272e957ce656133bf38946affdfa8ec2ff84d0/x/mayachain/manager_slasher_current.go#L635-642)

```go
rep := int(age / signingTransPeriod)
if vault.PubKey.Equals(available[rep%len(available)].PubKey) {
	// looks like the new vault is going to be the same as the
	// old vault, increment rep to ensure a differ asgard is
	// chosen (if there is more than one option)
	rep++
}
vault = available[rep%len(available)]
```

This is how the refund went from `…shjsm28zt8` to `…gw7sks62ev` and then to `…rgju0n3tcm`. Each new vault signs with its own UTXOs, so its copy does not conflict with the earlier ones on the Dash chain.

### C.5 The item is re-queued, and the old one is only marked

[`:665-667`](https://gitlab.com/mayachain/mayanode/-/blob/3e272e957ce656133bf38946affdfa8ec2ff84d0/x/mayachain/manager_slasher_current.go#L665-667), [`:712`](https://gitlab.com/mayachain/mayanode/-/blob/3e272e957ce656133bf38946affdfa8ec2ff84d0/x/mayachain/manager_slasher_current.go#L712), [`:721-725`](https://gitlab.com/mayachain/mayanode/-/blob/3e272e957ce656133bf38946affdfa8ec2ff84d0/x/mayachain/manager_slasher_current.go#L721-725)

```go
// Save the tx to as a new tx, select Asgard to send it this time.
tx.VaultPubKey = vault.PubKey
tx.VaultPubKeyEddsa = vault.PubKeyEddsa
// …
err = mgr.TxOutStore().UnSafeAddTxOutItem(ctx, mgr, tx, rescheduleHeight)
// …
// because the txout item has been rescheduled, thus mark the replaced tx out item as already send out, even it is not
// in this way bifrost will not send it out again cause node to be slashed.
// OUTHASH ONE-SHOT INVARIANT: this non-empty sentinel is what the gate above
// (tx.OutHash.IsEmpty) checks so the rescheduled item is not processed again.
txs.TxArray[i].OutHash = common.BlankTxID
```

The comment states the intent: mark the old item "as already send out, even it is not", so that bifrost does not send it again. That stops a *future* signing of the old item. It does nothing about a copy the old vault has *already* signed and broadcast, which is what confirmed in this incident.

### C.6 A late copy from the old vault can match nothing

[`x/mayachain/handler_common_outbound.go:452-454`](https://gitlab.com/mayachain/mayanode/-/blob/3e272e957ce656133bf38946affdfa8ec2ff84d0/x/mayachain/handler_common_outbound.go#L452-454), [`:474-477`](https://gitlab.com/mayachain/mayanode/-/blob/3e272e957ce656133bf38946affdfa8ec2ff84d0/x/mayachain/handler_common_outbound.go#L474-477)

```go
if !txOutItem.InHash.Equals(inTxID) || !txOutItem.OutHash.IsEmpty() {
	continue
}
// …
if !tx.ObservedPubKey.Equals(txOutItem.VaultPubKey) && !tx.ObservedPubKey.Equals(txOutItem.VaultPubKeyEddsa) {
	ctx.Logger().Info("tx out match mismatch", "field", "vault_pubkey", "expected", txOutItem.VaultPubKey, "observed", tx.ObservedPubKey, "inbound txid", inTxID, "outbound txid", tx.Tx.ID)
	continue
}
```

When the three refunds were observed at height 19771928, the copy from `…shjsm28zt8` (`a8e0f3fb…`) found its own original item already carrying `BlankTxID` (first check) and the live item assigned to `…rgju0n3tcm` (second check). The copy from `…gw7sks62ev` (`6654d37f…`) failed the same way. Only the copy from `…rgju0n3tcm` (`6ab3071d…`) matched.

### C.7 No match is treated as theft

[`:615-627`](https://gitlab.com/mayachain/mayanode/-/blob/3e272e957ce656133bf38946affdfa8ec2ff84d0/x/mayachain/handler_common_outbound.go#L615-627)

```go
if shouldSlash {
	ctx.Logger().Info("slash node account, no matched tx out item", "inbound txid", inTxID, "outbound tx", tx.Tx)

	if len(tx.Tx.Coins) != 1 || !tx.Tx.Coins[0].Amount.Equal(types.NewUint(1)) || !tx.Tx.Coins[0].Asset.Equals(common.ETHAsset) {
		msg := fmt.Sprintf("missing tx out in=%s", inTxID)
		if err := h.mgr.EventMgr().EmitEvent(ctx, NewEventSecurity(tx.Tx, msg)); err != nil {
			ctx.Logger().Error("fail to emit security event", "error", err)
		}
	}

	if err := h.slashV133(ctx, tx); err != nil {
		return nil, ErrInternal(err, "fail to slash account")
	}
```

These are the two `security` events (`missing tx out in=AACCBA1D…`) and the two slashes recorded at height 19771928 ([section 3](#3-timeline)). The payments themselves had already been made; the slash only decides who absorbs them.

### C.8 A large enough slash halts the chain

[`x/mayachain/manager_slasher_current.go:1230-1245`](https://gitlab.com/mayachain/mayanode/-/blob/3e272e957ce656133bf38946affdfa8ec2ff84d0/x/mayachain/manager_slasher_current.go#L1230-1245)

```go
pauseOnSlashThreshold := mgr.Keeper().GetConfigInt64(ctx, constants.PauseOnSlashThreshold)
if pauseOnSlashThreshold > 0 && totalBaseToSlash.GTE(cosmos.NewUint(uint64(pauseOnSlashThreshold))) {
	// set mimirs to pause the chain and ygg funding
	s.keeper.SetMimir(ctx, mimirStopFundYggdrasil, ctx.BlockHeight())
	// …
	key := fmt.Sprintf("Halt%sChain", coin.Asset.GetChain())
	s.keeper.SetMimir(ctx, key, ctx.BlockHeight())
	lockNetworkHaltMimir(ctx, mgr, key)
```

This produced the `STOPFUNDYGGDRASIL` and `HALTDASHCHAIN` = 19771928 mimir events at the same height.
