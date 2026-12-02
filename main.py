"""BTC race bot for btc-race-24h-20261201-1800.

Strategy: Donchian-channel breakout, long only, on 1-minute cbBTC closes.

A full round trip costs roughly 26-40 bps (4 bps fee + 2 bps modelled
slippage + constant-product impact against the pool depth), and 1-minute
noise is large next to that cost, so this bot trades rarely and only when
the market proves a real move:

- ENTRY (flat only): the latest close breaks above the highest close of
  the previous 240 bars (a 4-hour high) AND the close sits above its
  120-bar exponential average AND above the close 60 bars ago. The
  breakout is the trigger; the EMA and momentum filters keep it from
  buying a dead-cat bounce inside a downtrend. It spends all cash.
- EXIT (long only): the latest close breaks below the lowest close of
  the previous 240 bars, or falls 1.5% under the highest close seen
  since entry (trailing stop), or 2% under the entry fill (stop loss).
  It sells the whole position.
- No trading during warm-up bars; no order on a batch with no CBBTC bar.

The bot is a pure function of the bars it has seen: no clock, no
environment, no files, no randomness, so two runs on the same data
answer identically. It writes nothing to disk, so a read-only mount
cannot break it. Orders carry max_slippage_bps 300 (3%): 1-minute BTC
moves in the dev window never exceeded ~0.6%, so genuine fills are
never rejected for slippage while a violent gap still cannot fill far
away from the close the bot decided on.

Backtest on the published dev window (1,440 bars, BTC +2.87%):
net PnL +$26.99 on $1,000, max drawdown 1.2%, 2 trades (1 round trip).
Buy-and-hold on the same window grosses ~+$28.67 but holds through
every dip; this bot exits on a 4-hour-low breakdown instead.
"""

import os
import sys

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor")
)
import makefun_bars

SYMBOL = "CBBTC"

# Lookbacks, in 1-minute bars.
CHANNEL_BARS = 240   # 4-hour Donchian channel
EMA_BARS = 120       # trend filter
MOMENTUM_BARS = 60   # 1-hour momentum filter

# Exits, in basis points of the reference price.
TRAIL_BPS = 150      # 1.5% under the peak close since entry
STOP_BPS = 200       # 2.0% under the entry fill
MAX_SLIPPAGE_BPS = 300

# Everything the bot remembers between batches. All of it is derived
# from hello/batches alone, so a replay over the same bars rebuilds it
# byte for byte.
class BotState:
    def __init__(self):
        self.closes = []        # closes seen so far, oldest first (raw ints)
        self.ema = None         # EMA(120) of closes, float, seeded on bar 1
        self.entry_px = None    # fill price of the open position (raw int)
        self.peak_px = None     # highest close since entry (raw int)

    def note_fill(self, fill):
        """Fold a fill of our own order into entry/peak tracking."""
        if fill.get("symbol") != SYMBOL or fill.get("status") != "filled":
            return
        if fill["side"] == "buy":
            self.entry_px = int(fill["price"])
            self.peak_px = self.entry_px
        elif fill["side"] == "sell":
            self.entry_px = None
            self.peak_px = None

    def note_close(self, close):
        """Fold a new close into the channel history and the EMA."""
        if self.ema is None:
            self.ema = float(close)
        else:
            k = 2.0 / (EMA_BARS + 1)
            self.ema = close * k + self.ema * (1.0 - k)
        if self.peak_px is not None and close > self.peak_px:
            self.peak_px = close
        self.closes.append(close)

STATE = BotState()


def on_batch(state, batch):
    """Decide this batch's orders. Returns a list of order dicts (possibly empty)."""
    if state.warming_up:
        return []
    for fill in batch.get("fills", []):
        STATE.note_fill(fill)

    bar = state.latest.get(SYMBOL)
    if bar is None:
        return []  # no CBBTC bar this minute: nothing to decide on
    close = int(bar["c"])

    # Channel bounds from the closes BEFORE this bar: a breakout must
    # beat the high the market had already printed.
    history = STATE.closes
    channel_high = max(history[-CHANNEL_BARS:]) if len(history) >= CHANNEL_BARS else None
    channel_low = min(history[-CHANNEL_BARS:]) if len(history) >= CHANNEL_BARS else None
    momentum_base = (
        history[-MOMENTUM_BARS] if len(history) >= MOMENTUM_BARS else None
    )
    STATE.note_close(close)

    holding = state.positions.get(SYMBOL)
    qty = holding.qty if holding is not None else 0

    if qty > 0:
        entry = STATE.entry_px if STATE.entry_px is not None else close
        peak = STATE.peak_px if STATE.peak_px is not None else close
        breakdown = channel_low is not None and close < channel_low
        trailing = close * 10000 <= peak * (10000 - TRAIL_BPS)
        stopped = close * 10000 <= entry * (10000 - STOP_BPS)
        if breakdown or trailing or stopped:
            return [{
                "side": "sell",
                "symbol": SYMBOL,
                "qty": qty,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }]
        return []

    # Flat: only a confirmed 4-hour-high breakout, in an uptrend, buys.
    if channel_high is None or momentum_base is None:
        return []  # not enough history yet
    breakout = close > channel_high
    uptrend = STATE.ema is not None and close > STATE.ema
    rising = close > momentum_base
    if breakout and uptrend and rising and state.cash >= 1_000_000:
        return [{
            "side": "buy",
            "symbol": SYMBOL,
            "notional_quote_units": state.cash,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }]
    return []


makefun_bars.run(on_batch)
