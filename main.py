"""Steady Compass: conservative trend-following bot for xStocks.

Reads each batch of one-minute bars, keeps an exponential moving
average pair and a momentum score per symbol, holds only the one or
two strongest names while their trend is clearly positive, and sits
in cash otherwise. A peak-equity drawdown guard flattens everything
if the account slips too far, and extended run-ups are banked.
Long or cash only: no shorts, no leverage.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars  # noqa: E402

FAST_SPAN = 12
SLOW_SPAN = 48
MOMENTUM_BARS = 45
MIN_MOMENTUM = 0.0050
POSITION_FRACTION = 0.32
MAX_HELD = 2
TAKE_PROFIT = 0.060
STOP_LOSS = 0.030
DRAWDOWN_LIMIT = 0.045
RECHECK_EVERY = 5
MIN_HOLD_BARS = 180
MAX_HOLD_BARS = 540
SLIPPAGE_BPS = 250

closes = {}
ema_fast = {}
ema_slow = {}
entry_price = {}
entry_seq = {}
peak_equity = [0]
halted = [False]
last_action_seq = [-1000]


def _update(symbol, price):
    hist = closes.setdefault(symbol, [])
    hist.append(price)
    if len(hist) > 240:
        del hist[0]
    alpha_fast = 2.0 / (FAST_SPAN + 1)
    alpha_slow = 2.0 / (SLOW_SPAN + 1)
    if symbol not in ema_fast:
        ema_fast[symbol] = float(price)
        ema_slow[symbol] = float(price)
    else:
        ema_fast[symbol] += alpha_fast * (price - ema_fast[symbol])
        ema_slow[symbol] += alpha_slow * (price - ema_slow[symbol])


def _momentum(symbol):
    hist = closes.get(symbol, [])
    if len(hist) <= MOMENTUM_BARS:
        return None
    base = hist[-MOMENTUM_BARS - 1]
    if base <= 0:
        return None
    return hist[-1] / base - 1.0


def _score(symbol):
    mom = _momentum(symbol)
    if mom is None:
        return None
    spread = ema_fast[symbol] / ema_slow[symbol] - 1.0
    return mom + 2.0 * spread


def on_batch(state, batch):
    # Fold this batch of bars into the per-symbol histories.
    for bar in batch["bars"]:
        _update(bar["symbol"], int(bar["c"]))

    if state.warming_up:
        return []

    equity = state.equity
    if equity > peak_equity[0]:
        peak_equity[0] = equity

    orders = []

    # Hard drawdown guard: flatten and stay in cash for the run.
    if peak_equity[0] > 0 and equity < peak_equity[0] * (1.0 - DRAWDOWN_LIMIT):
        halted[0] = True
    if halted[0]:
        for symbol, held in list(state.positions.items()):
            if held.qty > 0:
                orders.append({"side": "sell", "symbol": symbol, "qty": held.qty,
                               "max_slippage_bps": SLIPPAGE_BPS})
        return orders

    # Per-position exits: take profit, stop loss, or a flipped trend.
    sold = set()
    for symbol, held in list(state.positions.items()):
        price = state.close(symbol)
        if price is None or held.qty <= 0:
            continue
        start = entry_price.get(symbol)
        if start is None:
            start = price
            entry_price[symbol] = price
            entry_seq.setdefault(symbol, state.seq)
        gain = price / start - 1.0
        mom_now = _momentum(symbol)
        held_bars = state.seq - entry_seq.get(symbol, state.seq)
        trend_down = (held_bars >= MIN_HOLD_BARS
                      and ema_fast.get(symbol, price) < ema_slow.get(symbol, price)
                      and mom_now is not None and mom_now < 0)
        if gain >= TAKE_PROFIT or gain <= -STOP_LOSS or trend_down or held_bars >= MAX_HOLD_BARS:
            orders.append({"side": "sell", "symbol": symbol, "qty": held.qty,
                           "max_slippage_bps": SLIPPAGE_BPS})
            sold.add(symbol)
            entry_price.pop(symbol, None)
            entry_seq.pop(symbol, None)

    # Rank every symbol by trend strength; keep only clear uptrends.
    ranked = []
    for symbol in state.symbols:
        score = _score(symbol)
        if score is None:
            continue
        mom = _momentum(symbol)
        if mom is not None and mom > MIN_MOMENTUM and ema_fast[symbol] >= ema_slow[symbol] * 0.999:
            ranked.append((score, symbol))
    ranked.sort(reverse=True)
    wanted = [symbol for _, symbol in ranked[:MAX_HELD]]

    # Sell held names that fell out of the wanted set, once held long enough.
    for symbol, held in list(state.positions.items()):
        held_bars = state.seq - entry_seq.get(symbol, state.seq)
        if (symbol not in wanted and symbol not in sold and held.qty > 0
                and held_bars >= MIN_HOLD_BARS):
            orders.append({"side": "sell", "symbol": symbol, "qty": held.qty,
                           "max_slippage_bps": SLIPPAGE_BPS})
            sold.add(symbol)
            entry_price.pop(symbol, None)
            entry_seq.pop(symbol, None)

    # Throttle fresh entries so fees do not churn the account.
    if state.seq - last_action_seq[0] < RECHECK_EVERY:
        return orders

    # Buy the wanted names we do not already hold.
    spent = 0
    for symbol in wanted:
        if symbol in state.positions or symbol in sold:
            continue
        budget = int(equity * POSITION_FRACTION)
        room = state.weight_room(symbol)
        if room < budget:
            budget = room
        if budget > state.cash - spent:
            budget = state.cash - spent
        if budget < 1_000_000:
            continue
        price = state.close(symbol)
        if price is None:
            continue
        orders.append({"side": "buy", "symbol": symbol,
                       "notional_quote_units": budget,
                       "max_slippage_bps": SLIPPAGE_BPS})
        entry_price[symbol] = price
        entry_seq[symbol] = state.seq
        spent += budget
        last_action_seq[0] = state.seq

    if orders:
        last_action_seq[0] = state.seq
    return orders


if __name__ == "__main__":
    makefun_bars.run(on_batch)
