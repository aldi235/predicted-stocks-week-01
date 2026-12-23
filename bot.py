#!/usr/bin/env python3
"""Harborline Steady Quality - live paper bot for predicted-stocks-week-01.

Race: five NYSE sessions (23, 24 early-close, 28, 29, 30 Dec 2026) on
predicted.gg paper money. Scoring is annualized MPPM(gamma=10), which
punishes variance hard, so the book stays small and boring on purpose:

  * 14 one-share buy clips across 10 liquid names (SPY QQQ AAPL MSFT NVDA
    JPM XOM PG COST UNH, with second clips in SPY/QQQ/JPM/PG),
    staged over the first three sessions, roughly 4-6% of the $100,000
    paper equity in total. No leverage, no shorts, no options, no crypto.
  * Hold through 29 Dec. Flatten everything 30 Dec 20:45 UTC, fifteen
    minutes before the final close, well before the 22:13 UTC deadline.
  * Kill switch: equity at or below $99,700 (-0.3%) flattens at once.
  * Profit lock: equity at or above $100,400 (+0.4%) flattens and stops,
    banking a positive excess return instead of gambling it back.
  * Every race order is tagged mf1.<commit8>.<n> with a persisted,
    strictly increasing counter, so a restart never reuses an id and a
    finished clip is never bought twice.

Env: CT_API_KEY (Bearer key, required unless --dry-run), COMMIT8,
STATE_FILE, PREDICTED_API_URL. Stdlib only; no secrets in code.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, time as dtime, timedelta, timezone

API_URL = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
API_KEY = os.environ.get("CT_API_KEY", "")
COMMIT8 = (os.environ.get("COMMIT8", "00000000") or "00000000")[:8]
STATE_FILE = os.environ.get("STATE_FILE", "bot_state.json")

DEADLINE = datetime(2026, 12, 30, 22, 13, tzinfo=timezone.utc)
FLATTEN_AT = datetime(2026, 12, 30, 20, 45, tzinfo=timezone.utc)
KILL_EQUITY = 99700.0
LOCK_EQUITY = 100400.0
ENTRY_AFTER = dtime(14, 35)          # five minutes after the 14:30 UTC open
SESSIONS = {                          # date -> close (UTC); 24th is early
    date(2026, 12, 23): dtime(21, 0),
    date(2026, 12, 24): dtime(18, 0),
    date(2026, 12, 28): dtime(21, 0),
    date(2026, 12, 29): dtime(21, 0),
    date(2026, 12, 30): dtime(21, 0),
}
# (session date, symbol) one-share clips: 5 + 4 + 5 = 14 buys.
CLIPS = [
    (date(2026, 12, 23), "SPY"), (date(2026, 12, 23), "QQQ"),
    (date(2026, 12, 23), "JPM"), (date(2026, 12, 23), "PG"),
    (date(2026, 12, 23), "XOM"),
    (date(2026, 12, 24), "AAPL"), (date(2026, 12, 24), "MSFT"),
    (date(2026, 12, 24), "COST"), (date(2026, 12, 24), "UNH"),
    (date(2026, 12, 28), "NVDA"), (date(2026, 12, 28), "SPY"),
    (date(2026, 12, 28), "QQQ"), (date(2026, 12, 28), "JPM"),
    (date(2026, 12, 28), "PG"),
]


def log(msg):
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"[{stamp}] {msg}", flush=True)


def load_state():
    try:
        with open(STATE_FILE) as fh:
            state = json.load(fh)
    except (OSError, ValueError):
        state = {}
    state.setdefault("counter", 0)
    state.setdefault("done_clips", [])
    state.setdefault("flattened", False)
    state.setdefault("start_equity", None)
    return state


def save_state(state):
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(state, fh)
    os.replace(tmp, STATE_FILE)


def api(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API_URL + path, data=data, method=method)
    req.add_header("Authorization", f"Bearer {API_KEY}")
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json")
    req.add_header("User-Agent",
                   "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                   "Chrome/130 Safari/537.36")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return resp.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", "replace")
        log(f"HTTP {err.code} {method} {path}: {raw[:400]}")
        try:
            return err.code, json.loads(raw)
        except ValueError:
            return err.code, {}
    except (urllib.error.URLError, TimeoutError, OSError) as err:
        log(f"NETERR {method} {path}: {err}")
        return 0, {}


def read_equity():
    status, data = api("GET", "/v1/account")
    if status != 200 or not isinstance(data, dict):
        log(f"account read failed status={status}")
        return None
    nested = data.get("account") if isinstance(data.get("account"), dict) else {}
    for key in ("equity", "portfolio_value", "cash", "balance"):
        for source in (data, nested):
            if source.get(key) is not None:
                try:
                    return float(source[key])
                except (TypeError, ValueError):
                    pass
    log(f"no equity field in account reply: {json.dumps(data)[:300]}")
    return None


def place(state, symbol, side, qty):
    state["counter"] = int(state["counter"]) + 1
    save_state(state)
    cid = f"mf1.{COMMIT8}.{state['counter']}"
    body = {"symbol": symbol, "asset_class": "stock", "type": "market",
            "side": side, "qty": str(qty), "client_order_id": cid}
    log(f"ORDER {side} {qty} {symbol} cid={cid}")
    status, data = api("POST", "/v1/orders", body)
    log(f"ORDER-RESP {status} {json.dumps(data)[:400]}")
    return status in (200, 201, 202)


def flatten(state, reason):
    if state["flattened"]:
        return True
    log(f"FLATTEN: {reason}")
    status, data = api("GET", "/v1/positions")
    rows = []
    if isinstance(data, dict):
        rows = data.get("positions") or data.get("data") or []
    elif isinstance(data, list):
        rows = data
    log(f"positions status={status} count={len(rows)}")
    ok = status == 200
    for pos in rows:
        if not isinstance(pos, dict):
            continue
        sym = pos.get("symbol") or pos.get("ticker")
        try:
            qty = int(float(pos.get("qty", pos.get("quantity", 0))))
        except (TypeError, ValueError):
            qty = 0
        if sym and qty > 0:
            ok = place(state, sym, "sell", qty) and ok
            time.sleep(0.5)
    if ok:
        state["flattened"] = True
        save_state(state)
        log("flat; done trading")
    return ok


def due_clips(state, now):
    """Clips whose session has started; a missed day rolls to the next."""
    today_close = SESSIONS.get(now.date())
    if today_close is None or now.time() < ENTRY_AFTER:
        return []
    cutoff = (datetime.combine(now.date(), today_close, tzinfo=timezone.utc)
              - timedelta(minutes=20))
    if now >= cutoff:
        return []
    done = set(state["done_clips"])
    return [(day, sym) for day, sym in CLIPS
            if day <= now.date() and f"{day.isoformat()}:{sym}" not in done]


def run():
    if not API_KEY:
        log("CT_API_KEY missing; refusing to start")
        return 2
    state = load_state()
    equity = read_equity()
    log(f"start equity={equity} commit8={COMMIT8} done={state['done_clips']} "
        f"flattened={state['flattened']}")
    if state["start_equity"] is None and equity:
        state["start_equity"] = equity
        save_state(state)
    while True:
        now = datetime.now(timezone.utc)
        if state["flattened"] or now >= DEADLINE:
            log("finished")
            return 0
        if now >= FLATTEN_AT:
            if flatten(state, "final session 20:45 UTC"):
                return 0
            time.sleep(30)
            continue
        clips = due_clips(state, now)
        for day, sym in clips:
            if place(state, sym, "buy", 1):
                state["done_clips"].append(f"{day.isoformat()}:{sym}")
                save_state(state)
            else:
                log(f"clip {day} {sym} not accepted; will retry next loop")
            time.sleep(0.5)
        if state["done_clips"]:
            equity = read_equity()
            if equity is not None:
                log(f"equity={equity:.2f} clips_done={len(state['done_clips'])}/14")
                if equity <= KILL_EQUITY:
                    flatten(state, f"kill switch equity {equity:.2f}")
                    return 0
                if equity >= LOCK_EQUITY:
                    flatten(state, f"profit lock equity {equity:.2f}")
                    return 0
        in_session = now.date() in SESSIONS and ENTRY_AFTER <= now.time() \
            < SESSIONS[now.date()]
        time.sleep(45 if in_session else 120)


def dry_run():
    print(f"clips={len(CLIPS)} symbols={sorted({s for _, s in CLIPS})}")
    for day, sym in CLIPS:
        print(f"  {day} buy 1 {sym}")
    print(f"flatten {FLATTEN_AT.isoformat()} kill<={KILL_EQUITY} "
          f"lock>={LOCK_EQUITY} deadline {DEADLINE.isoformat()}")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    sys.exit(dry_run() if args.dry_run else run())
