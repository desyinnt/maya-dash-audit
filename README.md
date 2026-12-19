# MAYAChain DASH triple-refund audit (18 December 2026)

Independent analysis of a DASH refund that MAYAChain paid three times on 18 December 2026, with read-only scripts that reproduce every figure from public data.

| | |
|---|---|
| What happened | The actor kept Dash blocks full for about three hours. A refund went unconfirmed past MAYAChain's 300-block window, was reassigned to a second and then a third vault, and all three copies confirmed together |
| Excess paid | 324.46 DASH |
| Stuffing cost | 14.30 DASH |
| Actor's net | ≈ +310.15 DASH (≈ $9,090 at $29.30) |
| Root cause | Reassignment to a different vault while the first vault's signed copy stays valid. THORChain documented this publicly in 2020 |

- **[REPORT.md](REPORT.md)**: the full report (timeline, the three payments, block-stuffing attribution and cost, fund flow, root cause, history since 2020, fix status, recommendations), with the relevant MAYAChain source code quoted in Appendix C.
- **[evidence/](evidence/)**: CSV and JSON output of the scripts, plus `run.log`.
- **[scripts/](scripts/)**: the scripts.

## Reproduce

Python 3.8 or later, standard library only:

```bash
./scripts/run_all.sh
```

The scripts only send read requests to public APIs (Mayanode, Midgard, Tendermint RPC, Insight, GitLab, CoinGecko). They sign and broadcast nothing. Responses are cached in `cache/` (git-ignored); live state and the price are always refetched.

## Status at time of writing (2026-12-19 06:08 UTC)

- MAYAChain runs 1.135.4. DASH signing is halted, the DASH chain has been halted since height 19771928, and churning is halted.
- The fix, 1.135.6 (mayanode !934 / !935), is an open merge request.
- THORChain's equivalent UTXO fix (thornode !5156 / !5505) is an open merge request.

## Scope and caveats

- DASH only. Public data only. Times are UTC.
- The platform holding the exit funds is inferred from wallet behaviour and is not identified.
- No claim is made about the identity of any person behind any address.
- See [REPORT.md §14](REPORT.md#14-limitations) for the full list of limitations.
