#!/usr/bin/env python3
"""OnchainOS Opportunity Router MVP.

Read-only by default: scans OnchainOS signal sources, ranks token candidates,
optionally runs token-scan / swap quote, and prints a judge-friendly report.
It never broadcasts a transaction.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import textwrap
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

CHAIN_IDS = {
    "ethereum": "1",
    "eth": "1",
    "xlayer": "196",
    "x layer": "196",
    "okb": "196",
    "solana": "501",
    "sol": "501",
    "bsc": "56",
    "bnb": "56",
    "base": "8453",
}

CHAIN_DISPLAY = {
    "1": "Ethereum",
    "196": "X Layer",
    "501": "Solana",
    "56": "BNB Chain",
    "8453": "Base",
}

DEXSCREENER_CHAIN = {
    "1": "ethereum",
    "196": "xlayer",
    "501": "solana",
    "56": "bsc",
    "8453": "base",
}

WALLET_TYPE = {
    "1": "Smart Money",
    "2": "KOL/Influencer",
    "3": "Whale",
}

NATIVE_SYMBOLS = {"eth", "sol", "okb", "bnb", "matic", "pol", "avax", "trx", "sui"}
STABLE_SYMBOLS = {"usdc", "usdt", "dai", "usdg"}
WRAPPED_NATIVE_SYMBOLS = {"weth", "wsol", "wokb", "wbnb", "wmatic", "wpol"}


def fnum(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", "")
    if text == "" or text.lower() in {"none", "null", "nan"}:
        return default
    try:
        return float(text)
    except Exception:
        return default


def fmt_usd(value: Any) -> str:
    n = fnum(value)
    sign = "-" if n < 0 else ""
    n = abs(n)
    if n >= 1_000_000_000:
        return f"{sign}${n/1_000_000_000:.2f}B"
    if n >= 1_000_000:
        return f"{sign}${n/1_000_000:.2f}M"
    if n >= 1_000:
        return f"{sign}${n/1_000:.2f}K"
    return f"{sign}${n:.2f}"


def fmt_pct(value: Any) -> str:
    if value is None or str(value).strip() == "":
        return "n/a"
    return f"{fnum(value):.2f}%"


def trunc(addr: str, n: int = 6) -> str:
    if not addr:
        return ""
    if len(addr) <= n * 2 + 3:
        return addr
    return f"{addr[:n]}...{addr[-n:]}"


def normalize_chain(chain: str) -> str:
    c = str(chain).strip().lower()
    return CHAIN_IDS.get(c, str(chain))


def display_chain(chain: str) -> str:
    cid = normalize_chain(chain)
    return CHAIN_DISPLAY.get(cid, str(chain))


def find_onchainos() -> str:
    exe = shutil.which("onchainos")
    if exe:
        return exe
    fallback = Path.home() / ".local" / "bin" / "onchainos"
    if fallback.exists():
        return str(fallback)
    raise SystemExit("onchainos CLI not found. Install/verify OKX OnchainOS CLI first.")


def onchainos_retries() -> int:
    """Small retry budget for read-only OnchainOS calls.

    The router never broadcasts transactions, so retrying scans/quotes is safe.
    Keep the cap low so judge/demo runs remain fast and token-efficient.
    """
    try:
        return max(1, min(5, int(os.environ.get("OKX_ROUTER_RETRIES", "2"))))
    except Exception:
        return 2


def run_json(args: list[str], timeout: int = 90) -> tuple[dict[str, Any], str, int]:
    exe = find_onchainos()
    env = os.environ.copy()
    env["PATH"] = f"{Path.home() / '.local' / 'bin'}:{env.get('PATH', '')}"
    last_obj: dict[str, Any] = {"ok": False, "error": "not run"}
    last_raw = ""
    last_code = 1
    attempts = onchainos_retries()

    for attempt in range(1, attempts + 1):
        try:
            proc = subprocess.run(
                [exe, *args],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=timeout,
                env=env,
            )
            raw = (proc.stdout or "").strip()
            err = (proc.stderr or "").strip()
            code = proc.returncode
        except subprocess.TimeoutExpired as exc:
            raw = (exc.stdout or "").strip() if isinstance(exc.stdout, str) else ""
            err = f"timeout after {timeout}s"
            code = 124

        last_raw = raw or err
        last_code = code
        if not raw:
            last_obj = {"ok": False, "error": err or f"exit {code}", "attempts": attempt}
        else:
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    return parsed, raw, code
                return {"ok": True, "data": parsed}, raw, code
            except Exception:
                last_obj = {"ok": False, "error": err or raw, "raw": raw, "attempts": attempt}

        # Retry only transport/CLI failures. A clean JSON response with ok:false
        # is a semantic result, e.g. no quote/route, and is handled by callers.
        if code == 0 or attempt >= attempts:
            break
        time.sleep(min(2 * attempt, 5))

    return last_obj, last_raw, last_code


def data_list(obj: dict[str, Any]) -> list[dict[str, Any]]:
    data = obj.get("data")
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    if isinstance(data, dict):
        for key in ("list", "items", "records", "tokens", "rankInfos"):
            value = data.get(key)
            if isinstance(value, list):
                return [x for x in value if isinstance(x, dict)]
    return []


def first_value(obj: Any, keys: Iterable[str]) -> Any:
    wanted = set(keys)
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in wanted and v not in (None, ""):
                return v
        for v in obj.values():
            found = first_value(v, wanted)
            if found not in (None, ""):
                return found
    elif isinstance(obj, list):
        for v in obj:
            found = first_value(v, wanted)
            if found not in (None, ""):
                return found
    return None


@dataclass
class Candidate:
    chain: str
    address: str
    symbol: str = "?"
    name: str = ""
    score: float = 0.0
    sources: set[str] = field(default_factory=set)
    metrics: dict[str, Any] = field(default_factory=dict)
    why: list[str] = field(default_factory=list)
    risks: list[str] = field(default_factory=list)
    quote: dict[str, Any] | None = None
    security: dict[str, Any] | None = None
    decision: str = "WATCH"

    def add_metric(self, key: str, value: Any) -> None:
        if value not in (None, ""):
            self.metrics[key] = value

    def add_score(self, points: float, reason: str) -> None:
        self.score += points
        self.why.append(reason)

    def add_risk(self, points: float, reason: str) -> None:
        self.score -= points
        self.risks.append(reason)


def merge_candidate(cands: dict[str, Candidate], cand: Candidate) -> Candidate:
    key = f"{normalize_chain(cand.chain)}:{cand.address}"
    if key not in cands:
        cands[key] = cand
        return cand
    dst = cands[key]
    dst.sources |= cand.sources
    if cand.symbol and dst.symbol in ("?", ""):
        dst.symbol = cand.symbol
    if cand.name and not dst.name:
        dst.name = cand.name
    dst.score += cand.score
    dst.why.extend(cand.why)
    dst.risks.extend(cand.risks)
    for k, v in cand.metrics.items():
        if k not in dst.metrics or dst.metrics[k] in (None, ""):
            dst.metrics[k] = v
    return dst


def candidate_from_signal(item: dict[str, Any], chain: str) -> Candidate | None:
    token = item.get("token") if isinstance(item.get("token"), dict) else {}
    address = token.get("tokenAddress") or token.get("tokenContractAddress") or item.get("tokenAddress")
    if not address:
        return None
    cand = Candidate(
        chain=chain,
        address=str(address),
        symbol=str(token.get("symbol") or token.get("tokenSymbol") or item.get("tokenSymbol") or "?"),
        name=str(token.get("name") or token.get("tokenName") or ""),
    )
    cand.sources.add("signal")
    wallet_type = WALLET_TYPE.get(str(item.get("walletType", "")), str(item.get("walletType", "unknown")))
    count = fnum(item.get("triggerWalletCount"))
    amount = fnum(item.get("amountUsd"))
    sold = fnum(item.get("soldRatioPercent"))
    holders = fnum(token.get("holders"))
    mcap = fnum(token.get("marketCapUsd"))
    top10 = fnum(token.get("top10HolderPercent"))

    cand.add_metric("wallet_type", wallet_type)
    cand.add_metric("trigger_wallets", count)
    cand.add_metric("signal_amount_usd", amount)
    cand.add_metric("sold_ratio_percent", sold)
    cand.add_metric("market_cap_usd", mcap)
    cand.add_metric("holders", holders)
    cand.add_metric("top10_holder_percent", top10)
    cand.add_metric("signal_price", item.get("price"))

    cand.add_score(18, f"{wallet_type} buy signal")
    if count >= 3:
        cand.add_score(10, f"{int(count)} trigger wallets")
    elif count >= 2:
        cand.add_score(5, f"{int(count)} trigger wallets")
    if amount >= 1_000:
        cand.add_score(8, f"signal amount {fmt_usd(amount)}")
    elif amount >= 300:
        cand.add_score(4, f"signal amount {fmt_usd(amount)}")
    if sold <= 20:
        cand.add_score(10, f"low sold ratio {fmt_pct(sold)}")
    elif sold >= 75:
        cand.add_risk(18, f"high sold ratio {fmt_pct(sold)}")
    if holders >= 500:
        cand.add_score(4, f"{int(holders)} holders")
    if top10 >= 35:
        cand.add_risk(12, f"top10 holders concentrated {fmt_pct(top10)}")
    elif 0 < top10 <= 25:
        cand.add_score(4, f"top10 holders {fmt_pct(top10)}")
    return cand


def candidate_from_hot(item: dict[str, Any], chain: str) -> Candidate | None:
    address = item.get("tokenContractAddress") or item.get("tokenAddress") or item.get("address")
    if not address:
        return None
    cand = Candidate(
        chain=str(item.get("chainIndex") or chain),
        address=str(address),
        symbol=str(item.get("tokenSymbol") or item.get("symbol") or "?"),
        name=str(item.get("tokenName") or item.get("name") or ""),
    )
    cand.sources.add("hot-token")
    volume = fnum(item.get("volume"))
    liquidity = fnum(item.get("liquidity"))
    inflow = fnum(item.get("inflowUsd"))
    holders = fnum(item.get("holders"))
    mcap = fnum(item.get("marketCap"))
    change = fnum(item.get("change"))
    tx_buy = fnum(item.get("txsBuy"))
    tx_sell = fnum(item.get("txsSell"))
    top10 = fnum(item.get("top10HoldPercent"))
    bundle = fnum(item.get("bundleHoldPercent"))
    dev = fnum(item.get("devHoldPercent"))
    risk = str(item.get("riskLevelControl") or "")

    for key, val in {
        "volume_usd": volume,
        "liquidity_usd": liquidity,
        "inflow_usd": inflow,
        "holders": holders,
        "market_cap_usd": mcap,
        "change_percent": change,
        "txs_buy": tx_buy,
        "txs_sell": tx_sell,
        "top10_holder_percent": top10,
        "bundle_hold_percent": bundle,
        "dev_hold_percent": dev,
        "risk_level_control": risk,
        "price": item.get("price"),
    }.items():
        cand.add_metric(key, val)

    cand.add_score(12, "hot/trending token")
    if volume >= 500_000:
        cand.add_score(10, f"volume {fmt_usd(volume)}")
    elif volume >= 100_000:
        cand.add_score(6, f"volume {fmt_usd(volume)}")
    elif volume >= 25_000:
        cand.add_score(3, f"volume {fmt_usd(volume)}")
    if liquidity >= 250_000:
        cand.add_score(8, f"liquidity {fmt_usd(liquidity)}")
    elif liquidity >= 50_000:
        cand.add_score(5, f"liquidity {fmt_usd(liquidity)}")
    elif 0 < liquidity < 10_000:
        cand.add_risk(20, f"very low liquidity {fmt_usd(liquidity)}")
    if inflow > 0:
        cand.add_score(5, f"positive inflow {fmt_usd(inflow)}")
    elif inflow < -25_000:
        cand.add_risk(8, f"negative inflow {fmt_usd(inflow)}")
    if tx_buy > tx_sell and tx_buy + tx_sell > 30:
        cand.add_score(4, f"buy/sell {int(tx_buy)}/{int(tx_sell)}")
    if holders >= 1_000:
        cand.add_score(5, f"{int(holders)} holders")
    elif 0 < holders < 100:
        cand.add_risk(8, f"few holders {int(holders)}")
    if top10 >= 35:
        cand.add_risk(12, f"top10 holders concentrated {fmt_pct(top10)}")
    if bundle >= 5:
        cand.add_risk(10, f"bundle holding {fmt_pct(bundle)}")
    if dev >= 5:
        cand.add_risk(8, f"dev holding {fmt_pct(dev)}")
    if risk and risk not in {"1", "LOW", "low"}:
        cand.add_risk(8, f"risk level control {risk}")
    return cand


def candidate_from_memepump(item: dict[str, Any], chain: str) -> Candidate | None:
    address = (
        item.get("tokenContractAddress")
        or item.get("tokenAddress")
        or item.get("address")
        or item.get("ca")
        or item.get("contractAddress")
    )
    if not address:
        return None
    cand = Candidate(
        chain=str(item.get("chainIndex") or chain),
        address=str(address),
        symbol=str(item.get("tokenSymbol") or item.get("symbol") or item.get("ticker") or "?"),
        name=str(item.get("tokenName") or item.get("name") or ""),
    )
    cand.sources.add("memepump")
    mcap = fnum(item.get("marketCap") or item.get("marketCapUsd"))
    volume = fnum(item.get("volume") or item.get("volumeUsd"))
    holders = fnum(item.get("holders") or item.get("holderCount"))
    bonding = fnum(item.get("bondingPercent") or item.get("bondingCurvePercent"))
    top10 = fnum(item.get("top10HoldingsPercent") or item.get("top10HoldPercent"))
    dev = fnum(item.get("devHoldingsPercent") or item.get("devHoldPercent"))
    snipers = fnum(item.get("snipersPercent") or item.get("sniperPercent"))
    bundlers = fnum(item.get("bundlersPercent") or item.get("bundleHoldPercent"))
    age = fnum(item.get("tokenAge") or item.get("ageMinutes"))

    for key, val in {
        "market_cap_usd": mcap,
        "volume_usd": volume,
        "holders": holders,
        "bonding_percent": bonding,
        "top10_holder_percent": top10,
        "dev_hold_percent": dev,
        "sniper_percent": snipers,
        "bundle_hold_percent": bundlers,
        "age_minutes": age,
    }.items():
        cand.add_metric(key, val)

    cand.add_score(10, "launchpad/memepump candidate")
    if bonding >= 90:
        cand.add_score(8, f"near/migrated bonding {fmt_pct(bonding)}")
    if volume >= 50_000:
        cand.add_score(6, f"launchpad volume {fmt_usd(volume)}")
    if holders >= 200:
        cand.add_score(4, f"{int(holders)} holders")
    if top10 >= 35:
        cand.add_risk(14, f"top10 holders concentrated {fmt_pct(top10)}")
    if dev >= 5:
        cand.add_risk(10, f"dev holding {fmt_pct(dev)}")
    if snipers >= 15:
        cand.add_risk(10, f"sniper concentration {fmt_pct(snipers)}")
    if bundlers >= 5:
        cand.add_risk(10, f"bundler concentration {fmt_pct(bundlers)}")
    return cand


def candidate_from_leaderboard_token(row: dict[str, Any], token: dict[str, Any], chain: str) -> Candidate | None:
    address = token.get("tokenContractAddress") or token.get("tokenAddress") or token.get("address")
    if not address:
        return None
    cand = Candidate(
        chain=chain,
        address=str(address),
        symbol=str(token.get("tokenSymbol") or token.get("symbol") or "?"),
        name=str(token.get("tokenName") or token.get("name") or ""),
    )
    cand.sources.add("leaderboard")
    wallet = str(row.get("walletAddress") or "")
    pnl_usd = fnum(row.get("realizedPnlUsd"))
    pnl_pct = fnum(row.get("realizedPnlPercent"))
    win_rate = fnum(row.get("winRatePercent"))
    volume = fnum(row.get("txVolume"))
    txs = fnum(row.get("txs"))
    token_pnl = fnum(token.get("tokenPnLUsd"))
    token_pnl_pct = fnum(token.get("tokenPnLPercent"))

    cand.add_metric("leader_wallet", trunc(wallet))
    cand.add_metric("leader_realized_pnl_usd", pnl_usd)
    cand.add_metric("leader_realized_pnl_percent", pnl_pct)
    cand.add_metric("leader_win_rate_percent", win_rate)
    cand.add_metric("leader_tx_volume_usd", volume)
    cand.add_metric("leader_txs", txs)
    cand.add_metric("leader_token_pnl_usd", token_pnl)
    cand.add_metric("leader_token_pnl_percent", token_pnl_pct)

    cand.add_score(10, f"appears in top trader PnL tokens ({trunc(wallet)})")
    if pnl_usd >= 5_000:
        cand.add_score(8, f"leader wallet PnL {fmt_usd(pnl_usd)}")
    elif pnl_usd >= 1_000:
        cand.add_score(5, f"leader wallet PnL {fmt_usd(pnl_usd)}")
    if win_rate >= 65:
        cand.add_score(6, f"leader win rate {fmt_pct(win_rate)}")
    elif win_rate < 35 and win_rate > 0:
        cand.add_risk(5, f"leader win rate only {fmt_pct(win_rate)}")
    if token_pnl >= 1_000:
        cand.add_score(6, f"leader made {fmt_usd(token_pnl)} on token")
    elif token_pnl >= 250:
        cand.add_score(3, f"leader made {fmt_usd(token_pnl)} on token")
    if token_pnl_pct >= 100:
        cand.add_score(4, f"leader token ROI {fmt_pct(token_pnl_pct)}")
    if volume >= 50_000:
        cand.add_score(4, f"leader volume {fmt_usd(volume)}")
    return cand


def collect_candidates(args: argparse.Namespace) -> tuple[dict[str, Candidate], list[str]]:
    chain = args.chain
    cands: dict[str, Candidate] = {}
    source_log: list[str] = []

    signal_cmd = [
        "signal", "list",
        "--chain", chain,
        "--wallet-type", args.wallet_type,
        "--min-address-count", str(args.min_address_count),
        "--min-amount-usd", str(args.min_signal_usd),
        "--limit", str(args.limit),
    ]
    obj, _, code = run_json(signal_cmd)
    source_log.append("onchainos " + " ".join(signal_cmd) + f" -> exit {code}, {len(data_list(obj))} rows")
    if obj.get("ok", True) is not False:
        for item in data_list(obj):
            cand = candidate_from_signal(item, chain)
            if cand:
                merge_candidate(cands, cand)

    hot_cmd = [
        "token", "hot-tokens",
        "--chain", chain,
        "--ranking-type", str(args.ranking_type),
        "--rank-by", str(args.rank_by),
        "--time-frame", str(args.time_frame),
        "--risk-filter", "true",
        "--stable-token-filter", "true",
        "--volume-min", str(args.min_volume_usd),
        "--liquidity-min", str(args.min_liquidity_usd),
        "--holders-min", str(args.min_holders),
        "--limit", str(args.limit),
    ]
    obj, _, code = run_json(hot_cmd)
    source_log.append("onchainos " + " ".join(hot_cmd) + f" -> exit {code}, {len(data_list(obj))} rows")
    if obj.get("ok", True) is not False:
        for item in data_list(obj):
            cand = candidate_from_hot(item, chain)
            if cand:
                merge_candidate(cands, cand)

    if args.include_memepump:
        mem_cmd = [
            "memepump", "tokens",
            "--chain", chain,
            "--stage", args.memepump_stage,
            "--min-volume", str(args.min_volume_usd),
            "--min-holders", str(args.min_holders),
        ]
        if args.memepump_protocol_ids:
            mem_cmd += ["--protocol-id-list", args.memepump_protocol_ids]
        obj, _, code = run_json(mem_cmd, timeout=120)
        rows = data_list(obj)[: args.limit]
        source_log.append("onchainos " + " ".join(mem_cmd) + f" -> exit {code}, {len(rows)} rows used")
        if obj.get("ok", True) is not False:
            for item in rows:
                cand = candidate_from_memepump(item, chain)
                if cand:
                    merge_candidate(cands, cand)

    if args.include_leaderboard:
        lb_cmd = [
            "leaderboard", "list",
            "--chain", chain,
            "--time-frame", str(args.leaderboard_time_frame),
            "--sort-by", str(args.leaderboard_sort_by),
        ]
        if args.leaderboard_wallet_type:
            lb_cmd += ["--wallet-type", args.leaderboard_wallet_type]
        obj, _, code = run_json(lb_cmd, timeout=120)
        rows = data_list(obj)[: args.leaderboard_wallet_rows]
        token_rows = 0
        source_log.append("onchainos " + " ".join(lb_cmd) + f" -> exit {code}, {len(rows)} leader rows used")
        if obj.get("ok", True) is not False:
            for row in rows:
                top_tokens = row.get("topPnlTokenList") if isinstance(row.get("topPnlTokenList"), list) else []
                for tok in top_tokens[: args.leaderboard_tokens_per_wallet]:
                    if not isinstance(tok, dict):
                        continue
                    token_rows += 1
                    cand = candidate_from_leaderboard_token(row, tok, chain)
                    if cand:
                        merge_candidate(cands, cand)
        if token_rows:
            source_log.append(f"leaderboard expanded into {token_rows} token mentions")

    # Cross-source bonus.
    for cand in cands.values():
        if len(cand.sources) >= 2:
            cand.add_score(12, f"confirmed by {len(cand.sources)} sources")

    return cands, source_log


def apply_security_scan(candidates: list[Candidate], chain: str, max_tokens: int = 10) -> str:
    cid = normalize_chain(chain)
    batch = candidates[:max_tokens]
    if not batch:
        return "security scan skipped: no candidates"
    tokens = ",".join(f"{cid}:{c.address}" for c in batch)
    obj, _, code = run_json(["security", "token-scan", "--tokens", tokens], timeout=120)
    if obj.get("ok", True) is False:
        return f"security scan failed: {obj.get('error', 'unknown error')}"
    rows = data_list(obj)
    # Match by address if possible; otherwise by order.
    by_addr = {}
    for row in rows:
        addr = first_value(row, ["tokenContractAddress", "tokenAddress", "contractAddress", "address"])
        if addr:
            by_addr[str(addr).lower()] = row
    for idx, cand in enumerate(batch):
        row = by_addr.get(cand.address.lower()) or (rows[idx] if idx < len(rows) else None)
        if not row:
            continue
        cand.security = row
        risk = str(first_value(row, ["riskLevel", "riskLevelControl", "risk_level"]) or "UNKNOWN").upper()
        cand.add_metric("security_risk", risk)
        if risk == "CRITICAL":
            cand.add_risk(80, "security scan CRITICAL")
        elif risk == "HIGH":
            cand.add_risk(35, "security scan HIGH")
        elif risk == "MEDIUM":
            cand.add_risk(10, "security scan MEDIUM")
        elif risk == "LOW":
            cand.add_score(4, "security scan LOW")
    return f"security scan exit {code}, scanned {len(batch)} candidates"


def apply_quotes(candidates: list[Candidate], chain: str, from_token: str, amount: str, quote_top: int) -> list[str]:
    logs = []
    if quote_top <= 0:
        return ["quotes skipped (--quote-top 0)"]
    for cand in candidates[:quote_top]:
        cmd = [
            "swap", "quote",
            "--from", from_token,
            "--to", cand.address,
            "--readable-amount", str(amount),
            "--chain", chain,
        ]
        obj, raw, code = run_json(cmd, timeout=90)
        cand.quote = obj
        if obj.get("ok", True) is False:
            cand.add_risk(30, "no OKX DEX quote")
            cand.add_metric("quote_status", "failed")
            logs.append("onchainos " + " ".join(cmd) + f" -> failed: {obj.get('error', 'unknown')}")
            continue
        cand.add_score(8, "OKX DEX quote available")
        cand.add_metric("quote_status", "ok")
        price_impact = first_value(obj, ["priceImpact", "priceImpactPercentage", "priceImpactPercent", "impact"])
        if price_impact not in (None, ""):
            pi = fnum(price_impact)
            abs_pi = abs(pi)
            cand.add_metric("price_impact", pi)
            if abs_pi > 10:
                cand.add_risk(35, f"very high price impact {fmt_pct(pi)}")
            elif abs_pi > 5:
                cand.add_risk(18, f"high price impact {fmt_pct(pi)}")
            else:
                cand.add_score(3, f"price impact {fmt_pct(pi)}")
        to_amount = first_value(obj, ["toTokenAmount", "receiveAmount", "toAmount", "toTokenAmountReadable"])
        to_dec = first_value(obj, ["decimal"])
        # Prefer the final toToken decimal if the quote shape has data[0].toToken.decimal.
        try:
            data0 = obj.get("data", [])[0]
            if isinstance(data0, dict) and isinstance(data0.get("toToken"), dict):
                to_dec = data0["toToken"].get("decimal", to_dec)
        except Exception:
            pass
        if to_amount not in (None, ""):
            readable = str(to_amount)
            dec = int(fnum(to_dec, -1))
            if dec >= 0 and str(to_amount).replace(".", "", 1).isdigit():
                readable_float = fnum(to_amount) / (10 ** dec)
                readable = f"{readable_float:.6g} {cand.symbol}"
            cand.add_metric("quote_receive", readable)
        dex_names = []
        try:
            for hop in obj.get("data", [])[0].get("dexRouterList", []):
                proto = hop.get("dexProtocol", {}) if isinstance(hop, dict) else {}
                name = proto.get("dexName")
                if name and name not in dex_names:
                    dex_names.append(name)
        except Exception:
            pass
        if dex_names:
            cand.add_metric("route", " -> ".join(dex_names))
        logs.append("onchainos " + " ".join(cmd) + f" -> exit {code}, quote ok")
    return logs


def contest_status(cand: Candidate, from_token: str) -> str:
    fs = from_token.lower()
    ts = cand.symbol.lower()
    if fs in STABLE_SYMBOLS and ts in STABLE_SYMBOLS:
        return "not qualifying: stable/stable"
    if fs in STABLE_SYMBOLS and ts in NATIVE_SYMBOLS | WRAPPED_NATIVE_SYMBOLS:
        return "likely excluded: native/wrapped-native leg"
    if fs in NATIVE_SYMBOLS | WRAPPED_NATIVE_SYMBOLS and ts in STABLE_SYMBOLS:
        return "likely excluded: native/stable"
    return "likely qualifying if competition pair rules accept this token"


def _first_pair_side(pair: dict[str, Any], side: str) -> dict[str, Any]:
    value = pair.get(side)
    return value if isinstance(value, dict) else {}


def _pair_matches_token(pair: dict[str, Any], address: str) -> bool:
    addr = address.lower()
    return (
        str(_first_pair_side(pair, "baseToken").get("address", "")).lower() == addr
        or str(_first_pair_side(pair, "quoteToken").get("address", "")).lower() == addr
    )


def dexscreener_market_snapshot(address: str, chain: str) -> dict[str, Any]:
    """Return a small token market snapshot used only as a last-mile risk fuse.

    OnchainOS remains the primary signal/quote source. DexScreener is used here
    to catch obvious fresh-pump traps that the OnchainOS quote/security fields do
    not encode: token age, 5m dump, and thin liquidity after a vertical move.
    """
    chain_id = normalize_chain(chain)
    ds_chain = DEXSCREENER_CHAIN.get(chain_id)
    if not ds_chain:
        return {}
    url = f"https://api.dexscreener.com/token-pairs/v1/{ds_chain}/{address}"
    req = urllib.request.Request(url, headers={"User-Agent": "okx-opportunity-router/0.1"})
    with urllib.request.urlopen(req, timeout=8) as resp:
        raw = resp.read(1_000_000).decode("utf-8", errors="replace")
    rows = json.loads(raw)
    if not isinstance(rows, list):
        return {}
    pairs = [p for p in rows if isinstance(p, dict) and _pair_matches_token(p, address)]
    if not pairs:
        return {}

    now_ms = time.time() * 1000.0
    ages = []
    for pair in pairs:
        created = fnum(pair.get("pairCreatedAt"), 0.0)
        if created > 0:
            ages.append(max(0.0, (now_ms - created) / 60000.0))
    # Oldest known pair is the closest approximation to token age available here.
    age_minutes = max(ages) if ages else 0.0
    primary = max(pairs, key=lambda p: fnum((p.get("liquidity") or {}).get("usd")))
    price_change = primary.get("priceChange") if isinstance(primary.get("priceChange"), dict) else {}
    liquidity = primary.get("liquidity") if isinstance(primary.get("liquidity"), dict) else {}
    volume = primary.get("volume") if isinstance(primary.get("volume"), dict) else {}
    txns = primary.get("txns") if isinstance(primary.get("txns"), dict) else {}
    m5 = txns.get("m5") if isinstance(txns.get("m5"), dict) else {}
    return {
        "market_source": "dexscreener",
        "pair_age_minutes": age_minutes,
        "pair_age_hours": age_minutes / 60.0 if age_minutes else 0.0,
        "price_change_m5": fnum(price_change.get("m5")),
        "price_change_h1": fnum(price_change.get("h1")),
        "price_change_h6": fnum(price_change.get("h6")),
        "price_change_h24": fnum(price_change.get("h24")),
        "liquidity_usd": fnum(liquidity.get("usd")),
        "volume_m5_usd": fnum(volume.get("m5")),
        "volume_h1_usd": fnum(volume.get("h1")),
        "m5_buys": fnum(m5.get("buys")),
        "m5_sells": fnum(m5.get("sells")),
        "market_pair_url": primary.get("url", ""),
    }


def apply_market_sanity(candidates: list[Candidate], chain: str, max_tokens: int = 12) -> str:
    batch = candidates[:max(0, max_tokens)]
    if not batch:
        return "market sanity skipped: no candidates"
    ok = 0
    failed = 0
    for cand in batch:
        try:
            snapshot = dexscreener_market_snapshot(cand.address, chain)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
            failed += 1
            continue
        if snapshot:
            ok += 1
            # Preserve stronger OnchainOS values when present; fill/enrich the rest.
            for key, value in snapshot.items():
                if key not in cand.metrics or cand.metrics.get(key) in (None, "", 0, 0.0):
                    cand.metrics[key] = value
    return f"market sanity enriched {ok}/{len(batch)} candidates" + (f", {failed} failed" if failed else "")


def apply_market_risk_gate(cand: Candidate) -> None:
    age = fnum(cand.metrics.get("pair_age_minutes") or cand.metrics.get("age_minutes"))
    liquidity = fnum(cand.metrics.get("liquidity_usd"))
    change = max(
        abs(fnum(cand.metrics.get("change_percent"))),
        abs(fnum(cand.metrics.get("price_change_h6"))),
        abs(fnum(cand.metrics.get("price_change_h24"))),
    )
    m5 = fnum(cand.metrics.get("price_change_m5"))
    h1 = fnum(cand.metrics.get("price_change_h1"))
    reasons: list[str] = []
    level = "LOW"

    if age and age < 360 and change >= 300 and m5 <= -5:
        level = "EXTREME"
        reasons.append(
            f"fresh pump exhaustion: age {age:.0f}m, pump +{change:.0f}%, m5 {m5:.1f}%"
        )
    if age and age < 240 and liquidity and liquidity < 50_000 and change >= 300:
        level = "EXTREME"
        reasons.append(
            f"very young low-liquidity pump: age {age:.0f}m, liquidity {fmt_usd(liquidity)}, pump +{change:.0f}%"
        )
    if age and age < 720 and m5 <= -10:
        level = "EXTREME"
        reasons.append(f"sharp fresh-token 5m dump {m5:.1f}%")
    elif age and age < 720 and m5 <= -5 and h1 < 0:
        level = "HIGH" if level == "LOW" else level
        reasons.append(f"fresh token fading: m5 {m5:.1f}%, h1 {h1:.1f}%")

    if reasons:
        cand.metrics["market_risk"] = level
        for reason in reasons:
            if not any(reason in existing for existing in cand.risks):
                cand.risks.append(reason)
    else:
        cand.metrics.setdefault("market_risk", "LOW")


def finalize_decisions(candidates: Iterable[Candidate], from_token: str) -> None:
    for cand in candidates:
        apply_market_risk_gate(cand)
        liquidity = fnum(cand.metrics.get("liquidity_usd"))
        if liquidity and liquidity < 10_000:
            cand.add_risk(20, f"liquidity below $10K ({fmt_usd(liquidity)})")
        if cand.quote and cand.quote.get("ok", True) is False:
            pass
        # Final labels. Keep CANDIDATE conservative: it means "safe enough
        # for human review", not "buy now". Very high post-signal sell-through
        # or concentrated holders should cap the result at WATCH even when
        # momentum/quote signals are strong.
        sold_ratio = fnum(cand.metrics.get("sold_ratio_percent"))
        top10 = fnum(cand.metrics.get("top10_holder_percent"))
        quote_failed = cand.metrics.get("quote_status") == "failed"
        hard_block = any("CRITICAL" in r or "honeypot" in r.lower() for r in cand.risks)
        risk_text = " | ".join(cand.risks).lower()
        high_sold_risk = "high sold ratio" in risk_text
        high_impact_risk = "high price impact" in risk_text
        market_risk = str(cand.metrics.get("market_risk", "LOW")).upper()
        high_market_risk = market_risk in {"HIGH", "EXTREME"}
        watch_cap = sold_ratio >= 85 or top10 >= 35 or quote_failed or high_sold_risk or high_impact_risk or high_market_risk
        if watch_cap and not any("capped at WATCH" in r for r in cand.risks):
            reasons = []
            if sold_ratio >= 85:
                reasons.append(f"sold ratio {fmt_pct(sold_ratio)}")
            elif high_sold_risk:
                reasons.append("high sold ratio risk")
            if top10 >= 35:
                reasons.append(f"top10 holders {fmt_pct(top10)}")
            if quote_failed:
                reasons.append("quote failed")
            if high_impact_risk:
                reasons.append("high price impact")
            if high_market_risk:
                reasons.append(f"market risk {market_risk}")
            cand.risks.append("capped at WATCH: " + ", ".join(reasons))

        quote_ok = cand.metrics.get("quote_status") == "ok"
        clean_quoted_candidate = cand.score >= 50 and quote_ok and not cand.risks
        strong_candidate = cand.score >= 65

        if hard_block:
            cand.decision = "BLOCK"
        elif (strong_candidate or clean_quoted_candidate) and not watch_cap:
            cand.decision = "CANDIDATE"
        elif cand.score >= 40:
            cand.decision = "WATCH"
        else:
            cand.decision = "REJECT"
        cand.add_metric("contest", contest_status(cand, from_token))


def render_text(candidates: list[Candidate], args: argparse.Namespace, logs: list[str], title: str = "scan summary") -> str:
    out = []
    out.append(f"OnchainOS Opportunity Router — {title}")
    out.append(f"Chain: {display_chain(args.chain)}")
    out.append(f"Quote plan: {args.amount} {args.from_token.upper()} -> candidate token")
    out.append("Mode: quote-only / no broadcast")
    out.append("")
    out.append("Sources queried:")
    for log in logs:
        out.append(f"- {log}")
    out.append("")
    if not candidates:
        out.append("No candidates found with current filters.")
        return "\n".join(out)

    for i, cand in enumerate(candidates, 1):
        out.append(f"{i}. {cand.symbol} / {trunc(cand.address)}")
        if cand.name:
            out.append(f"   Name: {cand.name}")
        out.append(f"   Address: {cand.address}")
        out.append(f"   Decision: {cand.decision}")
        out.append(f"   Score: {cand.score:.1f}")
        out.append(f"   Sources: {', '.join(sorted(cand.sources))}")
        metric_bits = []
        for key in ("market_cap_usd", "liquidity_usd", "volume_usd", "inflow_usd"):
            if key in cand.metrics and fnum(cand.metrics[key]) != 0:
                metric_bits.append(f"{key.replace('_', ' ')} {fmt_usd(cand.metrics[key])}")
        for key in ("holders", "top10_holder_percent", "sold_ratio_percent", "price_impact", "security_risk", "market_risk", "pair_age_minutes", "price_change_m5", "quote_status", "route", "leader_win_rate_percent", "leader_token_pnl_percent"):
            if key in cand.metrics:
                val = cand.metrics[key]
                if key.endswith("percent") or key in {"price_impact", "price_change_m5"}:
                    val = fmt_pct(val)
                elif key == "pair_age_minutes":
                    val = f"{fnum(val):.0f}m"
                metric_bits.append(f"{key.replace('_', ' ')} {val}")
        for key in ("leader_token_pnl_usd", "leader_realized_pnl_usd"):
            if key in cand.metrics and fnum(cand.metrics[key]) != 0:
                metric_bits.append(f"{key.replace('_', ' ')} {fmt_usd(cand.metrics[key])}")
        if metric_bits:
            out.append("   Metrics: " + "; ".join(metric_bits[:8]))
        out.append("   Why: " + ("; ".join(cand.why[:5]) if cand.why else "n/a"))
        out.append("   Risks: " + ("; ".join(cand.risks[:5]) if cand.risks else "none surfaced"))
        out.append(f"   Contest: {cand.metrics.get('contest', 'unknown')}")
        if cand.metrics.get("quote_receive"):
            out.append(f"   Quote receive: {cand.metrics.get('quote_receive')}")
        out.append("   Next: re-fetch quote before any live execution; require explicit confirmation.")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def render_markdown(candidates: list[Candidate], args: argparse.Namespace, logs: list[str]) -> str:
    body = render_text(candidates, args, logs, title="judge report")
    header = f"""# OnchainOS Opportunity Router — Judge Report

Generated: {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}

Purpose: demonstrate an OnchainOS-native signal → ranked candidate → risk gate → OKX DEX quote workflow.

Safety: this report is quote-only and does not broadcast transactions.

"""
    footer = """
## Execution Gate

Live execution is intentionally outside this scan. Before any trade:

1. Re-fetch a fresh OKX DEX quote.
2. Run / review security risk.
3. Confirm exact chain, from-token, to-token, and amount with the user.
4. Execute only through `onchainos swap execute` / `okx-dex-swap`.
5. Report broadcast hash, not guaranteed final settlement.
"""
    return header + "```text\n" + body + "```\n" + footer


def run_scan(args: argparse.Namespace) -> tuple[list[Candidate], list[str]]:
    cands, logs = collect_candidates(args)
    ranked = sorted(cands.values(), key=lambda c: c.score, reverse=True)
    if args.security_scan:
        logs.append(apply_security_scan(ranked, args.chain, max_tokens=min(10, args.limit)))
        ranked = sorted(ranked, key=lambda c: c.score, reverse=True)
    if getattr(args, "market_sanity", True):
        logs.append(apply_market_sanity(ranked, args.chain, max_tokens=min(12, max(args.limit, args.quote_top * 3))))
    logs.extend(apply_quotes(ranked, args.chain, args.from_token, str(args.amount), args.quote_top))
    finalize_decisions(ranked, args.from_token)
    return sorted(ranked, key=lambda c: c.score, reverse=True)[: args.limit], logs


def cmd_scan(args: argparse.Namespace) -> int:
    candidates, logs = run_scan(args)
    print(render_text(candidates, args, logs))
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    candidates, logs = run_scan(args)
    text = render_markdown(candidates, args, logs)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"Report written: {args.out}")
    else:
        print(text)
    return 0


def cmd_quote(args: argparse.Namespace) -> int:
    cmd = [
        "swap", "quote",
        "--from", args.from_token,
        "--to", args.to_token,
        "--readable-amount", str(args.amount),
        "--chain", args.chain,
    ]
    obj, raw, code = run_json(cmd, timeout=90)
    print("onchainos " + " ".join(cmd))
    if obj.get("ok", True) is False:
        print(f"Quote failed: {obj.get('error', 'unknown error')}")
        return 1
    print(json.dumps(obj, ensure_ascii=False, indent=2))
    return 0 if code == 0 else code


def add_common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--chain", default="solana", help="solana, xlayer, ethereum, base, bsc")
    p.add_argument("--from-token", default="usdc", help="CLI token map symbol or contract address, default usdc")
    p.add_argument("--amount", default="10", help="human-readable quote amount")
    p.add_argument("--limit", type=int, default=8, help="max candidates to print")
    p.add_argument("--quote-top", type=int, default=3, help="quote top N candidates; use 0 to skip quotes")
    p.add_argument("--security-scan", action="store_true", help="run batch token security scan for top candidates")
    p.add_argument("--wallet-type", default="1,2,3", help="signal wallet types: 1 smart, 2 KOL, 3 whale")
    p.add_argument("--min-address-count", type=int, default=2)
    p.add_argument("--min-signal-usd", type=float, default=250)
    p.add_argument("--ranking-type", default="4", help="hot tokens: 4 trending, 5 X-mentioned")
    p.add_argument("--rank-by", default="15", help="hot token sort field; 15 token score")
    p.add_argument("--time-frame", default="2", help="hot token timeframe: 1 5m, 2 1h, 3 4h, 4 24h")
    p.add_argument("--min-volume-usd", type=float, default=10_000)
    p.add_argument("--min-liquidity-usd", type=float, default=10_000)
    p.add_argument("--min-holders", type=int, default=100)
    p.add_argument("--include-memepump", action="store_true", help="add launchpad/memepump source; capped internally")
    p.add_argument("--memepump-stage", default="MIGRATED", choices=["NEW", "MIGRATING", "MIGRATED"])
    p.add_argument("--memepump-protocol-ids", default="", help="optional comma-separated launchpad protocol IDs")
    p.add_argument("--include-leaderboard", action="store_true", help="add top-trader leaderboard source; capped internally")
    p.add_argument("--leaderboard-time-frame", default="1", help="leaderboard timeframe, default 1")
    p.add_argument("--leaderboard-sort-by", default="4", help="leaderboard sort field, default 4")
    p.add_argument("--leaderboard-wallet-type", default="", help="optional leaderboard wallet type filter")
    p.add_argument("--leaderboard-wallet-rows", type=int, default=10, help="top leaderboard rows to expand")
    p.add_argument("--leaderboard-tokens-per-wallet", type=int, default=2, help="top PnL tokens per leaderboard wallet")
    p.add_argument("--market-sanity", action=argparse.BooleanOptionalAction, default=True, help="enrich top candidates with fresh-pump market-risk sanity checks")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="OnchainOS Opportunity Router: signals -> ranked candidates -> quote-only report",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent(
            """
            Examples:
              opportunity_router.py scan --chain solana --amount 10 --limit 8
              opportunity_router.py scan --chain xlayer --quote-top 0
              opportunity_router.py scan --chain solana --include-memepump --include-leaderboard --quote-top 1
              opportunity_router.py report --chain solana --include-memepump --include-leaderboard --out submission/sample-report.md
              opportunity_router.py quote --chain solana --from-token usdc --to-token <TOKEN_CA> --amount 10
            """
        ),
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    scan = sub.add_parser("scan", help="scan OnchainOS signals and print ranked candidates")
    add_common(scan)
    scan.set_defaults(func=cmd_scan)

    report = sub.add_parser("report", help="write or print markdown judge report")
    add_common(report)
    report.add_argument("--out", help="output markdown file")
    report.set_defaults(func=cmd_report)

    quote = sub.add_parser("quote", help="quote a specific token through OKX DEX")
    quote.add_argument("--chain", default="solana")
    quote.add_argument("--from-token", default="usdc")
    quote.add_argument("--to-token", required=True)
    quote.add_argument("--amount", default="10")
    quote.set_defaults(func=cmd_quote)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
