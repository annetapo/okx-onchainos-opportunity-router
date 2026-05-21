# Operator Notifications

The bot has two outputs:

- Full audit log: `runtime/<session>/events.jsonl`
- Human operator feed: compact Telegram-style status/events

The audit log keeps every scan detail. The operator feed deliberately avoids raw JSON and scan spam.

## Compact heartbeat example

```text
🟢 OKX micro live
`micro-many` · LIVE
`micro-many · 20260520-135047`

📌 Positions: `0/10`
🔁 Trades: `1/30` · closed `0`
🟢 PnL: `+0.0000 USDC`
📂 Open: `0`

🎯 Candidates
🟢 BOB · CANDIDATE · `105.0`
🟡 NOWAK · WATCH · `79.0`

🚧 No entry
⛔ BOB · impact above limit
⛔ Goblin · score 52.0 < min 75.0
```

## Important event examples

Buy:

```text
🔔 OKX event
`micro-many · 20260520-135047`

🕒 07:01 UTC
🟢 BUY BOB
💵 `1.0` USDC
🔗 `5Uekb2…JUvFjt`
```

Sell:

```text
🔔 OKX event
`micro-many · 20260520-135047`

🔴 SELL NOWAK
📍 stop loss
💰 `-0.1945 USDC` · `-19.46%`
🔗 `2JAqd6…qP2mw`
```

Execution failure:

```text
🔔 OKX event
`micro-many · 20260520-135047`

🚨 EXECUTION FAILED
📍 buy
`transaction simulation failed: Min return not reached.`
```

## What gets surfaced

- bot started / stopped;
- candidate qualified after repeated observations;
- buy selected / live execution started;
- position opened;
- position closed with reason and PnL;
- execution simulation failure;
- bot/runtime error;
- periodic compact status heartbeat.

## What stays out of Telegram

- raw JSON;
- every rejected token;
- long route payloads;
- repeated scan noise;
- unformatted stack traces.

The goal is for a human operator to understand: is the bot alive, what is open, what is PnL, what did it try, and why did it not enter — without reading log files.
