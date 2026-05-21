# OnchainOS Opportunity Router — Judge Report

Generated: 2026-05-21 08:13:17 UTC

Purpose: demonstrate an OnchainOS-native signal → ranked candidate → risk gate → OKX DEX quote workflow.

Safety: this report is quote-only and does not broadcast transactions.

```text
OnchainOS Opportunity Router — judge report
Chain: Solana
Quote plan: 10 USDC -> candidate token
Mode: quote-only / no broadcast

Sources queried:
- onchainos signal list --chain solana --wallet-type 1,2,3 --min-address-count 2 --min-amount-usd 250 --limit 8 -> exit 0, 8 rows
- onchainos token hot-tokens --chain solana --ranking-type 4 --rank-by 15 --time-frame 2 --risk-filter true --stable-token-filter true --volume-min 10000 --liquidity-min 10000 --holders-min 100 --limit 8 -> exit 0, 8 rows
- onchainos memepump tokens --chain solana --stage MIGRATED --min-volume 10000 --min-holders 100 -> exit 0, 8 rows used
- onchainos leaderboard list --chain solana --time-frame 1 --sort-by 4 -> exit 0, 5 leader rows used
- leaderboard expanded into 5 token mentions
- security scan exit 0, scanned 8 candidates
- market sanity enriched 12/12 candidates
- onchainos swap quote --from usdc --to FjgXCL8ov5BkvZGoY2QthvhUmx82mVkSmhni6nCJpump --readable-amount 10 --chain solana -> exit 0, quote ok
- onchainos swap quote --from usdc --to 26YRpwvWhTSBSAkQbhNP6AXBNrJe8uRxibAn7ZXXpump --readable-amount 10 --chain solana -> exit 0, quote ok
- onchainos swap quote --from usdc --to C4AYNMP4Hor2fNkLSkatgN8DuLfQRepGJpAVBhHUz5Ak --readable-amount 10 --chain solana -> exit 0, quote ok
- onchainos swap quote --from usdc --to BiywH8Eq2CbGhwMHKwCnfTiccWJwN7r1Q4Qn9hsypump --readable-amount 10 --chain solana -> exit 0, quote ok
- onchainos swap quote --from usdc --to 7HgfXftRBBqsYtAEYcqjGLQrNJLL6Tww9ek4rE3Apump --readable-amount 10 --chain solana -> exit 0, quote ok

1. TOLYBOT / FjgXCL...CJpump
   Name: TolyBot
   Address: FjgXCL8ov5BkvZGoY2QthvhUmx82mVkSmhni6nCJpump
   Decision: WATCH
   Score: 101.0
   Sources: hot-token, signal
   Metrics: market cap usd $1.26M; liquidity usd $240.34K; volume usd $46.75K; inflow usd $9.30K; holders 5576.0; top10 holder percent 16.32%; sold ratio percent 92.74%; price impact -0.68%
   Why: Smart Money buy signal; 3 trigger wallets; signal amount $1.04K; 5576 holders; top10 holders 16.32%
   Risks: high sold ratio 92.74%; high sold ratio 92.74%; capped at WATCH: sold ratio 92.74%
   Contest: likely qualifying if competition pair rules accept this token
   Quote receive: 7867.8 TOLYBOT
   Next: re-fetch quote before any live execution; require explicit confirmation.

2. SPCX / 26YRpw...XXpump
   Name: SpaceExplorationTechnologiesCorp
   Address: 26YRpwvWhTSBSAkQbhNP6AXBNrJe8uRxibAn7ZXXpump
   Decision: WATCH
   Score: 87.0
   Sources: leaderboard, signal
   Metrics: market cap usd $312.96K; liquidity usd $48.97K; holders 1017.0; top10 holder percent 24.87%; sold ratio percent 97.48%; price impact -1.08%; security risk LOW; market risk LOW
   Why: Smart Money buy signal; 3 trigger wallets; signal amount $434.42; 1017 holders; top10 holders 24.87%
   Risks: high sold ratio 97.48%; capped at WATCH: sold ratio 97.48%
   Contest: likely qualifying if competition pair rules accept this token
   Quote receive: 31528.3 SPCX
   Next: re-fetch quote before any live execution; require explicit confirmation.

3. PERPAD / C4AYNM...HUz5Ak
   Name: perpad
   Address: C4AYNMP4Hor2fNkLSkatgN8DuLfQRepGJpAVBhHUz5Ak
   Decision: CANDIDATE
   Score: 51.0
   Sources: signal
   Metrics: market cap usd $48.99K; liquidity usd $19.05K; holders 179.0; top10 holder percent 26.30%; sold ratio percent 42.88%; price impact -0.92%; security risk LOW; market risk LOW
   Why: KOL/Influencer buy signal; 6 trigger wallets; signal amount $2.24K; security scan LOW; OKX DEX quote available
   Risks: none surfaced
   Contest: likely qualifying if competition pair rules accept this token
   Quote receive: 201407 PERPAD
   Next: re-fetch quote before any live execution; require explicit confirmation.

4. VIRL / BiywH8...sypump
   Address: BiywH8Eq2CbGhwMHKwCnfTiccWJwN7r1Q4Qn9hsypump
   Decision: CANDIDATE
   Score: 51.0
   Sources: hot-token
   Metrics: market cap usd $5.62M; liquidity usd $436.81K; volume usd $125.03K; inflow usd $1.46K; holders 5754.0; top10 holder percent 8.62%; price impact -0.96%; security risk LOW
   Why: hot/trending token; volume $125.03K; liquidity $436.81K; positive inflow $1.46K; 5754 holders
   Risks: none surfaced
   Contest: likely qualifying if competition pair rules accept this token
   Quote receive: 1774.74 VIRL
   Next: re-fetch quote before any live execution; require explicit confirmation.

5. RKC / 7HgfXf...3Apump
   Address: 7HgfXftRBBqsYtAEYcqjGLQrNJLL6Tww9ek4rE3Apump
   Decision: WATCH
   Score: 48.0
   Sources: hot-token
   Metrics: market cap usd $6.01M; liquidity usd $729.05K; volume usd $45.64K; inflow usd $3.44K; holders 9804.0; top10 holder percent 12.47%; price impact -0.86%; security risk LOW
   Why: hot/trending token; volume $45.64K; liquidity $729.05K; positive inflow $3.44K; 9804 holders
   Risks: none surfaced
   Contest: likely qualifying if competition pair rules accept this token
   Quote receive: 1643.42 RKC
   Next: re-fetch quote before any live execution; require explicit confirmation.

6. WORLDCUP / 33eum8...T5pump
   Address: 33eum82LaAhtv5YkUq1BdwEviSErH5CnFxqVNLT5pump
   Decision: REJECT
   Score: 36.0
   Sources: hot-token
   Metrics: market cap usd $5.00M; liquidity usd $610.05K; volume usd $33.49K; inflow usd -$3.59K; holders 11941.0; top10 holder percent 24.38%; security risk LOW; market risk LOW
   Why: hot/trending token; volume $33.49K; liquidity $610.05K; buy/sell 271/189; 11941 holders
   Risks: none surfaced
   Contest: likely qualifying if competition pair rules accept this token
   Next: re-fetch quote before any live execution; require explicit confirmation.

7. PUMP / pumpCm...7H9Dfn
   Address: pumpCmXqMfrsAkQ5r49WcJnRayYRqmXz6ae8H7H9Dfn
   Decision: REJECT
   Score: 31.0
   Sources: leaderboard
   Metrics: liquidity usd $13.66M; market risk LOW; pair age minutes 447323m; price change m5 0.00%; leader win rate percent 100.00%; leader token pnl percent 2.95%; leader token pnl usd $2.95K; leader realized pnl usd $2.97K
   Why: appears in top trader PnL tokens (G4k98J...qyjQ3q); leader wallet PnL $2.97K; leader win rate 100.00%; leader made $2.95K on token; leader volume $103.10K
   Risks: none surfaced
   Contest: likely qualifying if competition pair rules accept this token
   Next: re-fetch quote before any live execution; require explicit confirmation.

8. ser / EwwHLq...EZpump
   Name: The Reply Guy
   Address: EwwHLq31hEMRki6WwEG6UiyKTHe8beoEL8LJ5EZpump
   Decision: REJECT
   Score: 26.0
   Sources: signal
   Metrics: market cap usd $89.50K; liquidity usd $24.29K; holders 666.0; top10 holder percent 20.79%; sold ratio percent 100.00%; market risk LOW; pair age minutes 334m; price change m5 23.76%
   Why: Smart Money buy signal; 3 trigger wallets; signal amount $1.11K; 666 holders; top10 holders 20.79%
   Risks: high sold ratio 100.00%; capped at WATCH: sold ratio 100.00%
   Contest: likely qualifying if competition pair rules accept this token
   Next: re-fetch quote before any live execution; require explicit confirmation.
```

## Execution Gate

Live execution is intentionally outside this scan. Before any trade:

1. Re-fetch a fresh OKX DEX quote.
2. Run / review security risk.
3. Confirm exact chain, from-token, to-token, and amount with the user.
4. Execute only through `onchainos swap execute` / `okx-dex-swap`.
5. Report broadcast hash, not guaranteed final settlement.
