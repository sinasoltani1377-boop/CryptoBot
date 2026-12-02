# ============================================================
# CryptoBot - Analysis Engine v34
# SINA + HAJRA Strategies
# ============================================================
from __future__ import annotations
import logging, math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

def safe_float(value, default=0.0):
    try:
        x = float(value)
        if math.isfinite(x):
            return x
    except Exception:
        pass
    return default

def candle_values(c):
    if isinstance(c, dict):
        return (safe_float(c.get("open", c.get("o", 0))), safe_float(c.get("high", c.get("h", 0))),
                safe_float(c.get("low", c.get("l", 0))), safe_float(c.get("close", c.get("c", 0))),
                safe_float(c.get("volume", c.get("v", 0))))
    if isinstance(c, (list, tuple)):
        if len(c) >= 6:
            return (safe_float(c[1]), safe_float(c[2]), safe_float(c[3]), safe_float(c[4]), safe_float(c[5]))
        if len(c) >= 5:
            return (safe_float(c[0]), safe_float(c[1]), safe_float(c[2]), safe_float(c[3]), safe_float(c[4]))
    return 0.0, 0.0, 0.0, 0.0, 0.0

def normalize_candles(candles):
    if not candles:
        return []
    if isinstance(candles, dict):
        for k in ("data", "result", "rows", "klines", "candles"):
            v = candles.get(k)
            if isinstance(v, list):
                candles = v
                break
    if not isinstance(candles, list):
        return []
    out = []
    for c in candles:
        _, h, l, cl, _ = candle_values(c)
        if h <= 0 or l <= 0 or cl <= 0 or h < l:
            continue
        out.append(c)
    return out

def closed(candles, count=2):
    arr = normalize_candles(candles)
    if len(arr) <= count:
        return []
    return arr[:-1]

def closes(cs): return [candle_values(c)[3] for c in cs]
def highs(cs): return [candle_values(c)[1] for c in cs]
def lows(cs): return [candle_values(c)[2] for c in cs]
def volumes(cs): return [candle_values(c)[4] for c in cs]

def body(c):
    o, _, _, cl, _ = candle_values(c)
    return abs(cl - o)

def candle_range(c):
    _, h, l, _, _ = candle_values(c)
    return max(h - l, 0.0)

def body_ratio(c):
    r = candle_range(c)
    return body(c) / r if r > 0 else 0.0

def upper_wick(c):
    o, h, _, cl, _ = candle_values(c)
    return max(0.0, h - max(o, cl))

def lower_wick(c):
    o, _, l, cl, _ = candle_values(c)
    return max(0.0, min(o, cl) - l)

def bullish(c):
    o, _, _, cl, _ = candle_values(c)
    return cl > o

def bearish(c):
    o, _, _, cl, _ = candle_values(c)
    return cl < o

# ==================== INDICATORS ====================
def ema(values, period):
    if len(values) < period or period <= 0:
        return None
    k = 2.0 / (period + 1.0)
    v = sum(values[:period]) / period
    for x in values[period:]:
        v = x * k + v * (1 - k)
    return v

def ema_series(values, period):
    if len(values) < period:
        return []
    k = 2.0 / (period + 1.0)
    out = [None] * (period - 1)
    v = sum(values[:period]) / period
    out.append(v)
    for x in values[period:]:
        v = x * k + v * (1 - k)
        out.append(v)
    return out

def ema_direction(cs):
    cls = closes(cs)
    e20 = ema(cls, 20); e50 = ema(cls, 50)
    e200 = ema(cls, 200) if len(cls) >= 200 else None
    if e20 is None or e50 is None:
        return "RANGE"
    p = cls[-1]
    if e200 is not None:
        if p > e20 > e50 > e200: return "BULLISH"
        if p < e20 < e50 < e200: return "BEARISH"
    if p > e20 > e50: return "BULLISH"
    if p < e20 < e50: return "BEARISH"
    return "RANGE"

def rsi(cs, period=14):
    cls = closes(cs)
    if len(cls) <= period:
        return 50.0
    gains, losses = [], []
    for i in range(1, len(cls)):
        d = cls[i] - cls[i - 1]
        gains.append(max(d, 0.0)); losses.append(max(-d, 0.0))
    ag = sum(gains[:period]) / period
    al = sum(losses[:period]) / period
    for i in range(period, len(gains)):
        ag = (ag * (period - 1) + gains[i]) / period
        al = (al * (period - 1) + losses[i]) / period
    if al == 0:
        return 100.0 if ag > 0 else 50.0
    rs = ag / al
    return 100.0 - (100.0 / (1.0 + rs))

def atr(cs, period=14):
    if len(cs) < period + 1:
        return 0.0
    trs = []
    pc = candle_values(cs[0])[3]
    for c in cs[1:]:
        _, h, l, cl, _ = candle_values(c)
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
        pc = cl
    if len(trs) < period:
        return 0.0
    v = sum(trs[:period]) / period
    for tr in trs[period:]:
        v = (v * (period - 1) + tr) / period
    return v

def adx(cs, period=14):
    if len(cs) < period * 2 + 1:
        return 0.0
    trv, pdm, mdm = [], [], []
    pc = candle_values(cs[0])[3]
    for i in range(1, len(cs)):
        _, h, l, cl, _ = candle_values(cs[i])
        _, ph, pl, _, _ = candle_values(cs[i - 1])
        up, dn = h - ph, pl - l
        pdm.append(up if up > dn and up > 0 else 0.0)
        mdm.append(dn if dn > up and dn > 0 else 0.0)
        trv.append(max(h - l, abs(h - pc), abs(l - pc)))
        pc = cl
    if len(trv) < period * 2:
        return 0.0
    tr14 = sum(trv[:period]); p14 = sum(pdm[:period]); m14 = sum(mdm[:period])
    dxs = []
    for i in range(period, len(trv)):
        tr14 = tr14 - tr14 / period + trv[i]
        p14 = p14 - p14 / period + pdm[i]
        m14 = m14 - m14 / period + mdm[i]
        if tr14 <= 0: continue
        pdi = 100.0 * p14 / tr14; mdi = 100.0 * m14 / tr14
        den = pdi + mdi
        dxs.append(100.0 * abs(pdi - mdi) / den if den > 0 else 0.0)
    if len(dxs) < period:
        return 0.0
    v = sum(dxs[:period]) / period
    for dx in dxs[period:]:
        v = (v * (period - 1) + dx) / period
    return v

def volume_spike(cs, mult=1.10, lb=20):
    vs = volumes(cs)
    if len(vs) < lb + 1:
        return False
    avg = sum(vs[-lb - 1:-1]) / lb
    return vs[-1] >= avg * mult if avg > 0 else False

def bollinger_bands(cs, period=20, sd=2.0):
    cls = closes(cs)
    if len(cls) < period:
        return 0.0, 0.0, 0.0
    r = cls[-period:]
    sma = sum(r) / period
    var = sum((x - sma) ** 2 for x in r) / period
    std = math.sqrt(var)
    return sma + std * sd, sma, sma - std * sd

# ==================== MARKET STRUCTURE ====================
def swing_high(cs, strength=2):
    if len(cs) < strength * 2 + 1: return None
    hs = highs(cs)
    for i in range(len(hs) - strength - 1, strength - 1, -1):
        v = hs[i]
        if all(v > hs[i-j] for j in range(1, strength+1)) and all(v >= hs[i+j] for j in range(1, strength+1)):
            return v
    return None

def swing_low(cs, strength=2):
    if len(cs) < strength * 2 + 1: return None
    ls = lows(cs)
    for i in range(len(ls) - strength - 1, strength - 1, -1):
        v = ls[i]
        if all(v < ls[i-j] for j in range(1, strength+1)) and all(v <= ls[i+j] for j in range(1, strength+1)):
            return v
    return None

def market_structure(cs, lookback=40):
    arr = cs[-lookback:] if len(cs) > lookback else cs
    if len(arr) < 20: return "RANGE"
    hs, ls, cls = highs(arr), lows(arr), closes(arr)
    mid = len(arr) // 2
    eh, lh = max(hs[:mid]), max(hs[mid:])
    el, ll = min(ls[:mid]), min(ls[mid:])
    a = atr(arr, 14)
    if a <= 0: return "RANGE"
    bull = (lh > eh and ll > el and cls[-1] > cls[mid] and (cls[-1] - cls[mid]) >= a * 0.25)
    bear = (lh < eh and ll < el and cls[-1] < cls[mid] and (cls[mid] - cls[-1]) >= a * 0.25)
    fc = closes(cs)
    if len(fc) >= 200:
        e200 = ema(fc, 200)
        if e200 is not None:
            if bull and fc[-1] < e200: bull = False
            if bear and fc[-1] > e200: bear = False
    if bull: return "BULLISH"
    if bear: return "BEARISH"
    return "RANGE"

# ==================== CONFIRMATION ====================
def strong_confirmation_5m(m5, direction):
    if len(m5) < 8: return False
    last, prev = m5[-1], m5[-2]
    recent = m5[-7:-1]
    _, ph, pl, _, _ = candle_values(prev)
    _, _, _, lc, _ = candle_values(last)
    if direction == "LONG":
        return ((bullish(prev) and bullish(last) and body_ratio(last) >= 0.35 and lc > ph) or
                (bullish(last) and body_ratio(last) >= 0.45 and lc > max(highs(recent))))
    if direction == "SHORT":
        return ((bearish(prev) and bearish(last) and body_ratio(last) >= 0.35 and lc < pl) or
                (bearish(last) and body_ratio(last) >= 0.45 and lc < min(lows(recent))))
    return False

def entry_trigger_5m(m5, direction):
    if strong_confirmation_5m(m5, direction): return True
    if len(m5) < 6: return False
    recent = m5[-4:-1]
    last = m5[-1]
    lc = candle_values(last)[3]
    if direction == "LONG":
        return bullish(last) and body_ratio(last) >= 0.30 and lc > max(highs(recent))
    if direction == "SHORT":
        return bearish(last) and body_ratio(last) >= 0.30 and lc < min(lows(recent))
    return False

def htf_breakout_confirm(h1, direction, lb=20, rw=5):
    if len(h1) < lb + rw + 1: return False
    hs, ls, cls = highs(h1), lows(h1), closes(h1)
    n = len(h1)
    lh = max(hs[n - lb - rw: n - rw])
    ll = min(ls[n - lb - rw: n - rw])
    rc = cls[n - rw:]
    if direction == "LONG": return any(c > lh for c in rc)
    if direction == "SHORT": return any(c < ll for c in rc)
    return False

def not_far_from_breakout(h1, direction, lb=20, rw=5, ma=0.7):
    if len(h1) < lb + rw + 1: return True
    hs, ls, cls = highs(h1), lows(h1), closes(h1)
    n = len(h1); p = cls[-1]; a = atr(h1, 14)
    if a <= 0: return True
    if direction == "LONG":
        lv = max(hs[n - lb - rw: n - rw]); d = p - lv
        return 0 <= d <= ma * a
    if direction == "SHORT":
        lv = min(ls[n - lb - rw: n - rw]); d = lv - p
        return 0 <= d <= ma * a
    return True

# ==================== CANDLE PATTERNS ====================
def is_doji(c, th=0.20):
    r = candle_range(c)
    return body(c) / r <= th if r > 0 else False

def bull_engulfing(p, c):
    po, _, _, pc, _ = candle_values(p)
    co, _, _, cc, _ = candle_values(c)
    return pc < po and cc > co and co <= pc and cc >= po and (cc - co) > (po - pc)

def bear_engulfing(p, c):
    po, _, _, pc, _ = candle_values(p)
    co, _, _, cc, _ = candle_values(c)
    return pc > po and cc < co and co >= pc and cc <= po and (co - cc) > (pc - po)

def is_morning_star(c1, c2, c3):
    if not bearish(c1) or not bullish(c3): return False
    if not is_doji(c2, 0.30): return False
    o1, _, _, c1c, _ = candle_values(c1)
    o3, _, _, c3c, _ = candle_values(c3)
    mid = (o1 + c1c) / 2
    return c3c > mid and c3c > o3

def is_evening_star(c1, c2, c3):
    if not bullish(c1) or not bearish(c3): return False
    if not is_doji(c2, 0.30): return False
    o1, _, _, c1c, _ = candle_values(c1)
    o3, _, _, c3c, _ = candle_values(c3)
    mid = (o1 + c1c) / 2
    return c3c < mid and c3c < o3

def is_inside_bar(p, c):
    _, ph, pl, _, _ = candle_values(p)
    _, ch, cl, _, _ = candle_values(c)
    return ch <= ph and cl >= pl

def bullish_reversal_pattern(ctx):
    if len(ctx) < 2: return False
    last, prev = ctx[-1], ctx[-2]
    r = candle_range(last)
    if r > 0 and lower_wick(last) / r >= 0.40 and lower_wick(last) >= body(last) * 0.8: return True
    if bull_engulfing(prev, last): return True
    if is_doji(last, 0.20) and (lower_wick(last) / r >= 0.45 if r > 0 else False): return True
    if len(ctx) >= 3:
        if is_morning_star(ctx[-3], ctx[-2], ctx[-1]): return True
        if is_inside_bar(ctx[-3], ctx[-2]):
            _, _, _, lc, _ = candle_values(last)
            _, _, _, ic, _ = candle_values(ctx[-2])
            if lc > ic and bullish(last): return True
    return False

def bearish_reversal_pattern(ctx):
    if len(ctx) < 2: return False
    last, prev = ctx[-1], ctx[-2]
    r = candle_range(last)
    if r > 0 and upper_wick(last) / r >= 0.40 and upper_wick(last) >= body(last) * 0.8: return True
    if bear_engulfing(prev, last): return True
    if is_doji(last, 0.20) and (upper_wick(last) / r >= 0.45 if r > 0 else False): return True
    if len(ctx) >= 3:
        if is_evening_star(ctx[-3], ctx[-2], ctx[-1]): return True
        if is_inside_bar(ctx[-3], ctx[-2]):
            _, _, _, lc, _ = candle_values(last)
            _, _, _, ic, _ = candle_values(ctx[-2])
            if lc < ic and bearish(last): return True
    return False

def rejection(c, direction, prev_c=None):
    r = candle_range(c)
    if r <= 0: return False
    if direction == "LONG":
        pin = (lower_wick(c) >= body(c) * 0.60 and lower_wick(c) / r >= 0.20 and candle_values(c)[3] >= candle_values(c)[0])
        if pin: return True
        if prev_c is not None and bull_engulfing(prev_c, c): return True
        return False
    if direction == "SHORT":
        pin = (upper_wick(c) >= body(c) * 0.60 and upper_wick(c) / r >= 0.20 and candle_values(c)[3] <= candle_values(c)[0])
        if pin: return True
        if prev_c is not None and bear_engulfing(prev_c, c): return True
        return False
    return False

def recent_rejection(cs, direction, lb=6):
    return any(rejection(c, direction) for c in cs[-lb:])

# ==================== FIBONACCI ====================
def find_last_impulse(h1, direction, lb=50):
    arr = h1[-lb:] if len(h1) > lb else h1
    if len(arr) < 15: return None, None
    hs, ls = highs(arr), lows(arr)
    if direction == "LONG":
        pi = hs.index(max(hs))
        if pi < 3: return None, None
        bp = ls[:pi]; ti = bp.index(min(bp))
        return bp[ti], hs[pi]
    ti = ls.index(min(ls))
    if ti < 3: return None, None
    bt = hs[:ti]; pi = bt.index(max(bt))
    return bt[pi], ls[ti]

def fib_pullback_zone(h1, direction, lp=0.35, hp=0.72):
    il, ih = find_last_impulse(h1, direction)
    if il is None or ih is None: return False
    rng = ih - il
    if rng <= 0: return False
    p = closes(h1)[-1]
    r = (ih - p) / rng if direction == "LONG" else (p - il) / rng
    return lp <= r <= hp

def fib_golden_zone(h1, direction):
    il, ih = find_last_impulse(h1, direction)
    if il is None or ih is None: return False
    rng = ih - il
    if rng <= 0: return False
    p = closes(h1)[-1]
    r = (ih - p) / rng if direction == "LONG" else (p - il) / rng
    return 0.382 <= r <= 0.618

# ==================== SWING LOW ZONE ====================
def near_swing_low_zone(h1, direction, lb=20, ab=0.6):
    arr = h1[-lb:] if len(h1) > lb else h1
    if len(arr) < 6: return False
    a = atr(h1)
    if a <= 0: return False
    p = closes(h1)[-1]
    if direction == "LONG":
        sl = swing_low(arr, 2)
        if sl is None: return False
        return abs(p - sl) <= ab * a and p >= sl * 0.995
    sh = swing_high(arr, 2)
    if sh is None: return False
    return abs(p - sh) <= ab * a and p <= sh * 1.005

# ==================== PULLBACK ====================
def near_ema_zone(h1, direction):
    cls = closes(h1)
    e20, e50 = ema(cls, 20), ema(cls, 50)
    a = atr(h1)
    if e20 is None or e50 is None or a <= 0: return False
    p = cls[-1]
    z = max(a * 0.50, p * 0.003)
    d = min(abs(p - e20), abs(p - e50))
    if d > z: return False
    if direction == "LONG": return p >= e50 * 0.995 and p <= e20 * 1.03
    return p <= e50 * 1.005 and p >= e20 * 0.97

def pullback_detected(h1, direction):
    if len(h1) < 25: return False
    cls = closes(h1)
    e20, e50 = ema(cls, 20), ema(cls, 50)
    a = atr(h1)
    if e20 is None or e50 is None or a <= 0: return False
    z = max(a * 0.50, cls[-1] * 0.003)
    rec = h1[-8:]
    if direction == "LONG":
        t = any(candle_values(c)[2] <= max(e20, e50) + z for c in rec)
        return t and cls[-1] > e20
    t = any(candle_values(c)[1] >= min(e20, e50) - z for c in rec)
    return t and cls[-1] < e20

def pullback_duration_ok(h1, direction, min_b=3, max_b=10):
    lb = max_b * 3
    arr = h1[-lb:] if len(h1) > lb else h1
    if len(arr) < min_b + 2: return False
    if direction == "LONG":
        pi = highs(arr).index(max(highs(arr)))
        bs = len(arr) - pi - 1
    else:
        ti = lows(arr).index(min(lows(arr)))
        bs = len(arr) - ti - 1
    return min_b <= bs <= max_b

def pullback_depth_ok(h1, direction, lb=30, mp=0.35, xp=0.78):
    arr = h1[-lb:] if len(h1) > lb else h1
    if len(arr) < 10: return True
    hs, ls, cls = highs(arr), lows(arr), closes(arr)
    p = cls[-1]; sh, sl = max(hs), min(ls); rng = sh - sl
    if rng <= 0: return True
    if direction == "LONG":
        if p >= sh * 0.999 or p <= sl: return False
        d = (sh - p) / rng
        return mp <= d <= xp
    if p <= sl * 1.001 or p >= sh: return False
    d = (p - sl) / rng
    return mp <= d <= xp

def rsi_in_pullback_zone(h1, direction, mr=40.0, xr=55.0):
    r = rsi(h1, 14)
    if direction == "LONG": return mr <= r <= xr
    return (100.0 - xr) <= r <= (100.0 - mr)

def rejection_at_zone(h1, direction, lb=3):
    e20 = ema(closes(h1), 20)
    e50 = ema(closes(h1), 50)
    a = atr(h1)
    if e20 is None or e50 is None or a <= 0: return False
    zb = a * 0.60
    eh, el = max(e20, e50), min(e20, e50)
    st = max(2, len(h1) - lb)
    for i in range(st, len(h1)):
        c = h1[i]
        _, h, l, _, _ = candle_values(c)
        if direction == "LONG":
            az = l <= eh + zb and l >= el - zb * 2.0
        else:
            az = h >= el - zb and h <= eh + zb * 2.0
        if not az: continue
        w = h1[max(0, i - 2):i + 1]
        if direction == "LONG" and bullish_reversal_pattern(w): return True
        if direction == "SHORT" and bearish_reversal_pattern(w): return True
    return False

def volume_decreasing_in_pullback(h1, direction, lb=4):
    vs = volumes(h1)
    if len(vs) < 21: return False
    base = sum(vs[-20:-lb]) / max(1, 20 - lb)
    rec = sum(vs[-lb:]) / lb
    return rec <= base * 1.10 if base > 0 else False

def mtf_pullback_confirmation(m15, direction):
    if len(m15) < 30: return False
    cls = closes(m15)
    e20, e50 = ema(cls, 20), ema(cls, 50)
    a15 = atr(m15)
    if e20 is None or e50 is None or a15 <= 0: return False
    p = cls[-1]
    z = max(a15 * 0.8, p * 0.004)
    if direction == "LONG":
        near = abs(p - e20) <= z or abs(p - e50) <= z
        if not near or p < e50 * 0.99: return False
    else:
        near = abs(p - e20) <= z or abs(p - e50) <= z
        if not near or p > e50 * 1.01: return False
    w = m15[-3:]
    if direction == "LONG": return bullish_reversal_pattern(w)
    return bearish_reversal_pattern(w)

def count_recent_pullbacks(h1, direction, lb=60, za=0.6):
    arr = h1[-lb:] if len(h1) > lb else h1
    if len(arr) < 25: return 1
    cls = closes(arr)
    e20s = ema_series(cls, 20)
    a = atr(arr, 14)
    if a <= 0: return 1
    z = a * za; cnt = 0; iz = False
    for i in range(20, len(arr)):
        e = e20s[i] if i < len(e20s) else None
        if e is None: continue
        _, _, l, c, _ = candle_values(arr[i])
        if direction == "LONG":
            t = l <= e + z; f = c > e + z * 2
        else:
            t = candle_values(arr[i])[1] >= e - z; f = c < e - z * 2
        if t and not iz:
            cnt += 1; iz = True
        elif f:
            iz = False
    return max(1, cnt)

def is_orderly_pullback(h1, direction, lb=5):
    if len(h1) < lb + 5: return False
    rec = h1[-lb:]
    ab = sum(body_ratio(c) for c in rec) / lb
    if ab > 0.60: return False
    for c in rec:
        r = candle_range(c)
        if r <= 0: continue
        if direction == "LONG" and bearish(c) and body_ratio(c) > 0.75: return False
        if direction == "SHORT" and bullish(c) and body_ratio(c) > 0.75: return False
    return True

# ==================== RANGE ====================
def detect_range_condition(h1, lb=40, mt=2):
    d = {"is_range": False, "high": 0.0, "low": 0.0, "mid": 0.0, "width_pct": 0.0, "touches_high": 0, "touches_low": 0}
    if len(h1) < lb + 5: return d
    if adx(h1, 14) >= 22: return d
    arr = h1[-lb:]
    hs, ls, cls = highs(arr), lows(arr), closes(arr)
    rh, rl = max(hs), min(ls); rng = rh - rl
    if rng <= 0 or rl <= 0: return d
    wp = (rng / rl) * 100
    if wp < 1.5 or wp > 15.0: return d
    a = atr(h1, 14)
    if a <= 0: return d
    tol = a * 0.5
    th = sum(1 for h in hs if h >= rh - tol)
    tl = sum(1 for l in ls if l <= rl + tol)
    if th < mt or tl < mt: return d
    lc = cls[-1]
    if lc > rh * 1.01 or lc < rl * 0.99: return d
    return {"is_range": True, "high": rh, "low": rl, "mid": (rh + rl) / 2, "width_pct": round(wp, 2), "touches_high": th, "touches_low": tl}

def price_near_range_boundary(h1, direction, rh, rl, am=0.8):
    if rh <= 0 or rl <= 0: return False
    a = atr(h1, 14)
    if a <= 0: return False
    p = closes(h1)[-1]; tol = a * am
    if direction == "LONG": return abs(p - rl) <= tol
    return abs(p - rh) <= tol

# ==================== BREAKOUT ====================
def local_breakout(m15, direction, lb=20):
    if len(m15) < lb + 2: return False, 0.0
    prev = m15[-lb - 1:-1]; last = m15[-1]
    lh, ll = max(highs(prev)), min(lows(prev))
    c = candle_values(last)[3]
    if direction == "LONG": return c > lh, lh
    if direction == "SHORT": return c < ll, ll
    return False, 0.0

def breakout_hold(m15, direction, lv):
    if lv <= 0 or len(m15) < 2: return False
    last = m15[-1]
    _, h, l, c, _ = candle_values(last)
    if direction == "LONG": return bullish(last) and c > lv and h >= c
    return bearish(last) and c < lv and l <= c

def is_squeeze(m15, lb=20):
    if len(m15) < lb + 15: return False
    ca = atr(m15[-15:], 14)
    hist = [atr(m15[-i-15:-i], 14) for i in range(15, lb + 15)]
    avg = sum(hist) / len(hist) if hist else 0
    return ca < avg * 0.9 if avg > 0 else False

def not_overextended(m15, direction, lv, ma=1.5):
    if len(m15) < 20 or lv <= 0: return False
    p = candle_values(m15[-1])[3]
    a = atr(m15, 14)
    if a <= 0: return False
    d = abs(p - lv)
    if direction == "LONG": return p > lv and d <= ma * a
    return p < lv and d <= ma * a

# ==================== REVERSAL ====================
def sweep_reclaim_recent(m15, direction, lb=12):
    if len(m15) < lb + 3: return False
    prev = m15[-lb - 3:-3]
    if not prev: return False
    ph, pl = max(highs(prev)), min(lows(prev))
    for c in m15[-3:]:
        _, h, l, cl, _ = candle_values(c)
        if direction == "LONG" and l < pl and cl > pl and bullish(c): return True
        if direction == "SHORT" and h > ph and cl < ph and bearish(c): return True
    return False

def structure_shift_5m(m5, direction):
    if len(m5) < 12: return False
    prev = m5[-8:-1]; last = m5[-1]
    cl = candle_values(last)[3]
    if direction == "LONG": return bullish(last) and body_ratio(last) >= 0.30 and cl > max(highs(prev))
    return bearish(last) and body_ratio(last) >= 0.30 and cl < min(lows(prev))

def _mtf_basic(m15, direction):
    if len(m15) < 25: return False
    cls = closes(m15)
    e20, e50 = ema(cls, 20), ema(cls, 50)
    if e20 is None or e50 is None: return False
    rec = m15[-3:]
    if direction == "LONG":
        c = sum(1 for cc in rec if bullish(cc))
        return c >= 2 and cls[-1] >= e20 * 0.999 and cls[-1] >= e50 * 0.995
    c = sum(1 for cc in rec if bearish(cc))
    return c >= 2 and cls[-1] <= e20 * 1.001 and cls[-1] <= e50 * 1.005

# ==================== SUPPORT / RESISTANCE ====================
def find_swing_points(cs, strength=2):
    if len(cs) < strength * 2 + 1: return []
    hs, ls = highs(cs), lows(cs)
    pts = []
    for i in range(strength, len(cs) - strength):
        h, l = hs[i], ls[i]
        ih = all(h >= hs[i-j] for j in range(1, strength+1)) and all(h >= hs[i+j] for j in range(1, strength+1))
        il = all(l <= ls[i-j] for j in range(1, strength+1)) and all(l <= ls[i+j] for j in range(1, strength+1))
        if ih: pts.append((h, "HIGH"))
        if il: pts.append((l, "LOW"))
    return pts

def cluster_sr_points(pts, tol=0.6):
    if not pts: return []
    pts = sorted(pts, key=lambda x: x[0])
    clusters = [[pts[0]]]
    for p in pts[1:]:
        lp = clusters[-1][-1][0]
        if lp > 0 and abs(p[0] - lp) / lp * 100 <= tol:
            clusters[-1].append(p)
        else:
            clusters.append([p])
    res = []
    for cl in clusters:
        prices = [c[0] for c in cl]
        types = [c[1] for c in cl]
        avg = sum(prices) / len(prices)
        hc = types.count("HIGH"); lc = types.count("LOW")
        lt = "RESISTANCE" if hc > lc else "SUPPORT" if lc > hc else "MIXED"
        res.append({"price": avg, "strength": len(cl), "type": lt, "touches": len(cl)})
    res.sort(key=lambda x: x["strength"], reverse=True)
    return res

def get_sr_levels(cs, lb=150, nl=6, tol=0.6):
    arr = cs[-lb:] if len(cs) > lb else cs
    if len(arr) < 20: return []
    pts = find_swing_points(arr, 2)
    if len(pts) < 3: return []
    clusters = cluster_sr_points(pts, tol=tol)
    return [c for c in clusters if c["strength"] >= 2][:nl]

def detect_real_breakout(cs, sr, direction):
    if len(cs) < 5 or not sr: return None
    a = atr(cs, 14)
    if a <= 0: return None
    last, prev = cs[-1], cs[-2]
    _, lh, ll, lc, lv = candle_values(last)
    _, ph, pl, pc, _ = candle_values(prev)
    bl = abs(lc - candle_values(last)[0])
    vl = volumes(cs[-21:]) if len(cs) >= 21 else volumes(cs[:-1])
    av = sum(vl) / len(vl) if vl else 0
    for lv_lvl in sr:
        p = lv_lvl["price"]
        if direction == "LONG":
            if lv_lvl["type"] not in ("RESISTANCE", "MIXED"): continue
            if lc <= p or (lc - p) < a * 0.3: continue
            if lh > lc and (lh - max(lc, p)) > bl * 1.5: continue
            if av > 0 and lv < av * 1.2: continue
            if not (bullish(prev) or (lc > pc and bullish(last))): continue
            return {"level": p, "type": lv_lvl["type"], "strength": lv_lvl["strength"], "atr": a}
        else:
            if lv_lvl["type"] not in ("SUPPORT", "MIXED"): continue
            if lc >= p or (p - lc) < a * 0.3: continue
            if ll < lc and (min(lc, p) - ll) > bl * 1.5: continue
            if av > 0 and lv < av * 1.2: continue
            if not (bearish(prev) or (lc < pc and bearish(last))): continue
            return {"level": p, "type": lv_lvl["type"], "strength": lv_lvl["strength"], "atr": a}
    return None

def detect_fake_breakout(cs, sr, direction):
    if len(cs) < 3 or not sr: return False
    last = cs[-1]
    _, lh, ll, lc, _ = candle_values(last)
    for lvl in sr:
        p = lvl["price"]
        if direction == "LONG":
            if lh > p and lc < p:
                w = lh - p; r = lh - ll
                if r > 0 and w / r > 0.5: return True
        else:
            if ll < p and lc > p:
                w = p - ll; r = lh - ll
                if r > 0 and w / r > 0.5: return True
    return False

def find_rejection_at_sr(cs, sr, direction):
    if len(cs) < 5 or not sr: return None
    a = atr(cs, 14)
    if a <= 0: return None
    tol = a * 0.5
    last, prev = cs[-1], cs[-2]
    _, lh, ll, lc, _ = candle_values(last)
    _, ph, pl, pc, _ = candle_values(prev)
    for lvl in sr:
        p = lvl["price"]
        if direction == "LONG":
            if lvl["type"] not in ("SUPPORT", "MIXED"): continue
            t = (ll <= p + tol) or (pl <= p + tol)
            if not t or lc <= p or lc > p + a * 2.5: continue
            if not bullish_reversal_pattern(cs[-3:]): continue
            r = lh - ll
            if r > 0 and (lower_wick(last) / r) < 0.20 and not bullish(last): continue
            return {"level": p, "type": lvl["type"], "strength": lvl["strength"], "atr": a}
        else:
            if lvl["type"] not in ("RESISTANCE", "MIXED"): continue
            t = (lh >= p - tol) or (ph >= p - tol)
            if not t or lc >= p or lc < p - a * 2.5: continue
            if not bearish_reversal_pattern(cs[-3:]): continue
            r = lh - ll
            if r > 0 and (upper_wick(last) / r) < 0.20 and not bearish(last): continue
            return {"level": p, "type": lvl["type"], "strength": lvl["strength"], "atr": a}
    return None

# ==================== STRATEGIES ====================
def detect_sina_strategy(h1, m15, m5, direction):
    if len(m5) < 25 or len(m15) < 20 or len(h1) < 20:
        return {"valid": False, "reason": "INSUFFICIENT_DATA"}
    live_c = m5[-1]
    live_p = candle_values(live_c)[3]
    if live_p <= 0:
        return {"valid": False, "reason": "INVALID_LIVE_PRICE"}
    if len(m5) < 22:
        return {"valid": False, "reason": "INSUFFICIENT_CLOSED_M5"}
    prev_c = candle_values(m5[-2])[3]
    if prev_c <= 0:
        return {"valid": False, "reason": "NO_PREV_CLOSE"}
    vols = volumes(m5)
    cv = vols[-1]; av = sum(vols[-21:-1]) / 20
    if av <= 0:
        return {"valid": False, "reason": "ZERO_AVG_VOLUME"}
    vr = cv / av
    r5 = rsi(m5, 14)
    bu, bm, bl = bollinger_bands(m5, 20, 2.0)
    if bu <= 0 or bl <= 0:
        return {"valid": False, "reason": "BB_FAILED"}
    chg = ((live_p - prev_c) / prev_c) * 100
    e20h = ema(closes(h1), 20); e50h = ema(closes(h1), 50)
    rng = candle_range(live_c)
    wt_b = rng > 0 and upper_wick(live_c) / rng > 0.55
    wt_bl = rng > 0 and lower_wick(live_c) / rng > 0.55
    if direction == "LONG":
        if vr < 3.0: return {"valid": False, "reason": f"VOL_LOW({vr:.1f}x)"}
        if chg < 3.0: return {"valid": False, "reason": f"CHG_LOW({chg:.1f}%)"}
        if r5 < 60 or r5 > 80: return {"valid": False, "reason": f"RSI_OUT({r5:.1f})"}
        if live_p < bu: return {"valid": False, "reason": "NO_BB_BREAKOUT"}
        if live_p < bm: return {"valid": False, "reason": "BELOW_BB_MID"}
        if wt_b: return {"valid": False, "reason": "BEARISH_WICK_TRAP"}
        if e20h is not None and e50h is not None and e20h < e50h and chg < 5.0:
            return {"valid": False, "reason": "1H_DOWNTREND_WEAK_PUMP"}
        s = 10
        if vr >= 5.0: s += 1
        if 65 <= r5 <= 75: s += 1
        if chg >= 5.0: s += 1
        return {"valid": True, "reason": "VALID", "score": min(s, 13), "mtf": True, "change_24h": round(chg, 2), "vol_ratio": round(vr, 2)}
    elif direction == "SHORT":
        if vr < 3.0: return {"valid": False, "reason": f"VOL_LOW({vr:.1f}x)"}
        if chg > -3.0: return {"valid": False, "reason": f"CHG_NOT_NEG({chg:.1f}%)"}
        if r5 > 40 or r5 < 20: return {"valid": False, "reason": f"RSI_OUT({r5:.1f})"}
        if live_p > bl: return {"valid": False, "reason": "NO_BB_BREAKDOWN"}
        if live_p > bm: return {"valid": False, "reason": "ABOVE_BB_MID"}
        if wt_bl: return {"valid": False, "reason": "BULLISH_WICK_TRAP"}
        if e20h is not None and e50h is not None and e20h > e50h and chg > -5.0:
            return {"valid": False, "reason": "1H_UPTREND_WEAK_DUMP"}
        s = 10
        if vr >= 5.0: s += 1
        if 25 <= r5 <= 35: s += 1
        if chg <= -5.0: s += 1
        return {"valid": True, "reason": "VALID", "score": min(s, 13), "mtf": True, "change_24h": round(chg, 2), "vol_ratio": round(vr, 2)}
    return {"valid": False, "reason": "INVALID_DIRECTION"}

def detect_hajra_strategy(h1, m15, m5, direction):
    direction = str(direction).upper()
    if direction not in ("LONG", "SHORT"):
        return {"valid": False, "reason": "INVALID_DIRECTION"}
    if len(m5) < 30 or len(m15) < 25 or len(h1) < 25:
        return {"valid": False, "reason": "INSUFFICIENT_DATA"}
    m5c = m5[:-1]; m15c = m15[:-1]
    if len(m5c) < 25 or len(m15c) < 22:
        return {"valid": False, "reason": "INSUFFICIENT_CLOSED"}
    sr = get_sr_levels(m15c, 100, 6)
    if not sr:
        return {"valid": False, "reason": "NO_SR_LEVELS"}
    a = atr(m5c, 14)
    if a <= 0:
        return {"valid": False, "reason": "NO_ATR"}
    live_c = m5[-1]
    lo, hi, ll, lc_cl, lv = candle_values(live_c)
    rng = hi - ll
    if rng <= 0:
        return {"valid": False, "reason": "ZERO_RANGE"}
    sup_c, res_c = [], []
    if direction == "LONG":
        sup_c = [l for l in sr if l["type"] in ("SUPPORT", "MIXED") and l["strength"] >= 2]
        if not sup_c:
            return {"valid": False, "reason": "NO_STRONG_SUPPORT"}
        sup = sup_c[0]["price"]
        if not (ll < sup and lc_cl > sup):
            return {"valid": False, "reason": "NO_SWEEP_LONG"}
        lwp = (min(lo, lc_cl) - ll) / rng
        if lwp < 0.5:
            return {"valid": False, "reason": f"WEAK_LOWER_WICK({lwp:.2f})"}
        if (min(lo, lc_cl) - ll) < a * 0.3:
            return {"valid": False, "reason": "WICK_TOO_SMALL"}
        if lc_cl < (hi + ll) / 2:
            return {"valid": False, "reason": "CLOSE_NOT_UPPER_HALF"}
    else:
        res_c = [l for l in sr if l["type"] in ("RESISTANCE", "MIXED") and l["strength"] >= 2]
        if not res_c:
            return {"valid": False, "reason": "NO_STRONG_RESISTANCE"}
        res = res_c[0]["price"]
        if not (hi > res and lc_cl < res):
            return {"valid": False, "reason": "NO_SWEEP_SHORT"}
        uwp = (hi - max(lo, lc_cl)) / rng
        if uwp < 0.5:
            return {"valid": False, "reason": f"WEAK_UPPER_WICK({uwp:.2f})"}
        if (hi - max(lo, lc_cl)) < a * 0.3:
            return {"valid": False, "reason": "WICK_TOO_SMALL"}
        if lc_cl > (hi + ll) / 2:
            return {"valid": False, "reason": "CLOSE_NOT_LOWER_HALF"}
    vols = volumes(m5c)
    if len(vols) < 20:
        return {"valid": False, "reason": "INSUFFICIENT_VOLUME"}
    av = sum(vols[-20:]) / 20
    if av <= 0:
        return {"valid": False, "reason": "ZERO_AVG_VOLUME"}
    vr = lv / av
    if vr < 1.5:
        return {"valid": False, "reason": f"LOW_VOLUME({vr:.1f}x)"}
    r = rsi(m5c, 14)
    if direction == "LONG" and r > 45:
        return {"valid": False, "reason": f"RSI_NOT_OVERSOLD({r:.1f})"}
    if direction == "SHORT" and r < 55:
        return {"valid": False, "reason": f"RSI_NOT_OVERBOUGHT({r:.1f})"}
    s = 8
    st = sup_c[0]["strength"] if direction == "LONG" else res_c[0]["strength"]
    if st >= 3: s += 1
    if vr >= 2.5: s += 1
    if direction == "LONG" and r < 30: s += 1
    if direction == "SHORT" and r > 70: s += 1
    return {"valid": True, "reason": f"VALID_HAJRA_{direction}", "score": min(s, 12), "mtf": True, "vol_ratio": round(vr, 2), "rsi": round(r, 1)}
def detect_range_trading(h1, m15, m5, direction):
    """
    RANGE_TRADING v2 - Improved with ADX filter, anti-breakout, volume spike checks
    """
    direction = str(direction).upper()
    if direction not in ("LONG", "SHORT"):
        return {"valid": False, "reason": "INVALID_DIRECTION"}

    if len(m15) < 55 or len(h1) < 30:
        return {"valid": False, "reason": "INSUFFICIENT_DATA"}

    adx_val = adx(h1, 14)
    if adx_val > 25:
        return {"valid": False, "reason": f"ADX_TOO_HIGH({adx_val:.1f})"}

    m15c = m15[:-1]
    m5c = m5[:-1]
    if len(m15c) < 50 or len(m5c) < 21:
        return {"valid": False, "reason": "INSUFFICIENT_CLOSED"}

    range_candles = m15c[-50:]
    r_high = max(highs(range_candles))
    r_low = min(lows(range_candles))
    if r_low <= 0 or r_high <= r_low:
        return {"valid": False, "reason": "INVALID_RANGE"}

    rng = r_high - r_low
    width_pct = (rng / r_low) * 100
    if width_pct < 2.0 or width_pct > 12.0:
        return {"valid": False, "reason": f"RANGE_WIDTH_OUT({width_pct:.1f}%)"}

    tol_h = r_high * 0.003
    tol_l = r_low * 0.003
    touches_high = sum(1 for h in highs(range_candles) if h >= r_high - tol_h)
    touches_low = sum(1 for l in lows(range_candles) if l <= r_low + tol_l)
    if touches_high < 2 or touches_low < 2:
        return {"valid": False, "reason": f"FEW_TOUCHES(H:{touches_high}/L:{touches_low})"}

    live = m5[-1]
    _, lc_h, lc_l, lc_c, lc_v = candle_values(live)
    live_rng = lc_h - lc_l
    if live_rng <= 0:
        return {"valid": False, "reason": "ZERO_RANGE"}
    br = body_ratio(live)

    if (lc_c > r_high or lc_c < r_low) and br > 0.6:
        return {"valid": False, "reason": "BREAKOUT_IN_PROGRESS"}

    if not (r_low * 0.998 <= lc_c <= r_high * 1.002):
        return {"valid": False, "reason": "PRICE_OUTSIDE_RANGE"}

    avg_vol = sum(volumes(m5c)[-20:]) / 20
    if avg_vol > 0 and lc_v > avg_vol * 2.5:
        return {"valid": False, "reason": f"VOLUME_SPIKE({lc_v/avg_vol:.1f}x)"}

    rsi_val = rsi(m5c, 14)
    lw_pct = lower_wick(live) / live_rng
    uw_pct = upper_wick(live) / live_rng

    if direction == "LONG":
        dist_sup = ((lc_c - r_low) / r_low) * 100
        if dist_sup > 1.2:
            return {"valid": False, "reason": f"NOT_NEAR_SUPPORT({dist_sup:.2f}%)"}
        if lw_pct < 0.4:
            return {"valid": False, "reason": f"WEAK_LOWER_WICK({lw_pct:.2f})"}
        if not (bullish(live) or br < 0.2):
            return {"valid": False, "reason": "NOT_BULLISH_OR_DOJI"}
        if rsi_val >= 45:
            return {"valid": False, "reason": f"RSI_NOT_OVERSOLD({rsi_val:.1f})"}

        score = 7
        if touches_high >= 3 and touches_low >= 3: score += 1
        if rsi_val < 32: score += 1
        if lw_pct > 0.55: score += 1
        if 3.0 <= width_pct <= 8.0: score += 1

        return {
            "valid": True, "reason": "VALID_RANGE_LONG", "score": min(score, 11),
            "mtf": True, "range_high": r_high, "range_low": r_low,
            "rsi": round(rsi_val, 1), "width_pct": round(width_pct, 2),
        }
    else:
        dist_res = ((r_high - lc_c) / r_high) * 100
        if dist_res > 1.2:
            return {"valid": False, "reason": f"NOT_NEAR_RESISTANCE({dist_res:.2f}%)"}
        if uw_pct < 0.4:
            return {"valid": False, "reason": f"WEAK_UPPER_WICK({uw_pct:.2f})"}
        if not (bearish(live) or br < 0.2):
            return {"valid": False, "reason": "NOT_BEARISH_OR_DOJI"}
        if rsi_val <= 55:
            return {"valid": False, "reason": f"RSI_NOT_OVERBOUGHT({rsi_val:.1f})"}

        score = 7
        if touches_high >= 3 and touches_low >= 3: score += 1
        if rsi_val > 68: score += 1
        if uw_pct > 0.55: score += 1
        if 3.0 <= width_pct <= 8.0: score += 1

        return {
            "valid": True, "reason": "VALID_RANGE_SHORT", "score": min(score, 11),
            "mtf": True, "range_high": r_high, "range_low": r_low,
            "rsi": round(rsi_val, 1), "width_pct": round(width_pct, 2),
        }
# ==================== HTF CONTEXT ====================
def context_allows(strategy, daily, h4, direction, h4_adx):
    if strategy in ("FAST_TREND", "AMD_STRATEGY", "SINA_STRATEGY", "HAJRA_STRATEGY"):
        return True
    expected = "BULLISH" if direction == "LONG" else "BEARISH"
    daily_opp = daily in ("BULLISH", "BEARISH") and daily != expected
    h4_opp = h4 in ("BULLISH", "BEARISH") and h4 != expected
    if strategy in ("RANGE_TRADING", "BB_REVERSION", "SR_REJECTION"):
        if daily_opp and h4_opp and h4_adx >= 30: return False
        return True
    if strategy in ("TREND_FOLLOWING", "PULLBACK", "BREAKOUT", "SR_BREAKOUT"):
        if daily_opp: return False
        if h4_opp and h4_adx >= 22: return False
        return True
    if strategy == "REVERSAL":
        if daily_opp and h4_opp: return False
        if daily_opp and h4_adx >= 22: return False
        if h4_opp and h4_adx >= 28: return False
        return True
    return True

# ==================== BTC FILTER ====================
def btc_filter(direction, btc_context, strategy=""):
    if not btc_context: return "ALLOW"
    expected = "BULLISH" if direction == "LONG" else "BEARISH"
    if strategy in ("FAST_TREND", "AMD_STRATEGY", "SINA_STRATEGY", "HAJRA_STRATEGY"):
        btc_m15 = btc_context.get("m15") or "RANGE"
        if btc_m15 in ("BULLISH", "BEARISH") and btc_m15 != expected:
            return "BLOCK"
        return "ALLOW"
    btc_h4 = btc_context.get("h4") or "RANGE"
    btc_h1 = btc_context.get("h1") or "RANGE"
    btc_adx_h4 = float(btc_context.get("adx_h4") or 0.0)
    btc_adx_h1 = float(btc_context.get("adx_h1") or 0.0)
    dd = btc_context.get("daily") or "RANGE"
    da = float(btc_context.get("adx_daily") or 0.0)
    oh4 = btc_h4 in ("BULLISH", "BEARISH") and btc_h4 != expected
    oh1 = btc_h1 in ("BULLISH", "BEARISH") and btc_h1 != expected
    do = dd in ("BULLISH", "BEARISH") and dd != expected
    if oh1 and btc_adx_h1 >= 22: return "BLOCK"
    if strategy in ("RANGE_TRADING", "BB_REVERSION", "SR_REJECTION"):
        if oh4 and btc_adx_h4 >= 35: return "BLOCK"
        return "ALLOW"
    if oh4 and do and max(btc_adx_h4, da) >= 30: return "BLOCK"
    if oh4 and btc_adx_h4 >= 30: return "BLOCK"
    if oh4 and btc_adx_h4 >= 22: return "WARN"
    if do and da >= 30 and not oh4: return "WARN"
    return "ALLOW"

# ==================== TRADE LEVELS ====================
def calculate_trade_levels(h1, m5, direction, strategy="DEFAULT"):
    if direction not in ("LONG", "SHORT") or not h1 or not m5:
        return None
    entry = closes(m5)[-1]
    if entry <= 0: return None
    if strategy == "RANGE_TRADING": return _calc_range_levels(h1, m5, direction, entry)
    if strategy == "BB_REVERSION": return _calc_bb_reversion_levels(h1, m5, direction, entry)
    if strategy == "FAST_TREND": return _calc_fast_trend_levels(h1, m5, direction, entry)
    if strategy == "AMD_STRATEGY": return _calc_amd_levels(h1, m5, direction, entry)
    if strategy == "SINA_STRATEGY": return _calc_sina_levels(h1, m5, direction, entry)
    if strategy == "HAJRA_STRATEGY": return _calc_hajra_levels(h1, m5, direction, entry)
    return _calc_trend_levels(h1, m5, direction, entry)

def _calc_sina_levels(h1, m5, direction, entry):
    a1 = atr(h1, 14); a5 = atr(m5, 14) if len(m5) >= 15 else a1 / 12
    if a1 <= 0: return None
    sd = max(a1 * 2.0, a5 * 5.0)
    max_sd = entry * 0.06
    sd = min(sd, max_sd)
    if direction == "LONG":
        sl = entry - sd
        tp1 = entry + sd * 1.5; tp2 = entry + sd * 2.5; tp3 = entry + sd * 4.0
        if not (sl < entry < tp1 < tp2 < tp3): return None
    else:
        sl = entry + sd
        tp1 = entry - sd * 1.5; tp2 = entry - sd * 2.5; tp3 = entry - sd * 4.0
        if not (sl > entry > tp1 > tp2 > tp3): return None
    return {"entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp3, "risk": sd, "rr": "1:1.5/1:2.5/1:4.0", "trail_mode": "BREAKEVEN_AT_TP1", "breakeven_at_tp1": True, "sl_source": "sina_atr", "tp_source": "r_multiple"}

def _calc_hajra_levels(h1, m5, direction, entry):
    m5c = m5[:-1] if len(m5) > 15 else m5
    a5 = atr(m5c, 14)
    a1 = atr(h1, 14)
    if a5 <= 0 or a1 <= 0: return None
    live = m5[-1]
    _, hi, ll, _, _ = candle_values(live)
    sr = get_sr_levels(m5c, 100, 6)
    if direction == "LONG":
        sl = ll - a5 * 0.3
        risk = entry - sl
        if risk <= 0 or risk > entry * 0.05: return None
        cands = [l for l in sr if l["type"] in ("RESISTANCE", "MIXED") and l["price"] > entry + risk * 1.0]
        tp1 = min(cands, key=lambda x: x["price"])["price"] if cands else entry + risk * 1.5
        tp2 = entry + risk * 2.5; tp3 = entry + risk * 4.0
        if not (sl < entry < tp1 < tp2 < tp3): return None
    else:
        sl = hi + a5 * 0.3
        risk = sl - entry
        if risk <= 0 or risk > entry * 0.05: return None
        cands = [l for l in sr if l["type"] in ("SUPPORT", "MIXED") and l["price"] < entry - risk * 1.0]
        tp1 = max(cands, key=lambda x: x["price"])["price"] if cands else entry - risk * 1.5
        tp2 = entry - risk * 2.5; tp3 = entry - risk * 4.0
        if not (sl > entry > tp1 > tp2 > tp3): return None
    return {"entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp3, "risk": risk, "rr": "1:1.5/1:2.5/1:4.0", "trail_mode": "BREAKEVEN_AT_TP1", "breakeven_at_tp1": True, "sl_source": "hajra_wick", "tp_source": "sr_levels"}

def _calc_trend_levels(h1, m5, direction, entry):
    a1 = atr(h1, 14); a5 = atr(m5, 14) if len(m5) >= 15 else 0.0
    if a1 <= 0: return None
    n = len(h1)
    if n < 25: return None
    sl_sw = None
    if direction == "LONG":
        for i in range(n - 3, max(n - 25, 2), -1):
            try:
                li = candle_values(h1[i])[2]
                if li < candle_values(h1[i-1])[2] and li < candle_values(h1[i-2])[2] and li < candle_values(h1[i+1])[2] and li < entry * 0.995:
                    sl_sw = li; break
            except: continue
        sd = (entry - sl_sw) + a1 * 0.35 if sl_sw else entry * 0.015
        min_sd = max(entry * 0.015, a5 * 3.0 if a5 > 0 else 0)
        sd = max(min_sd, min(sd, entry * 0.025))
        sl = entry - sd
    else:
        for i in range(n - 3, max(n - 25, 2), -1):
            try:
                hi = candle_values(h1[i])[1]
                if hi > candle_values(h1[i-1])[1] and hi > candle_values(h1[i-2])[1] and hi > candle_values(h1[i+1])[1] and hi > entry * 1.005:
                    sl_sw = hi; break
            except: continue
        sd = (sl_sw - entry) + a1 * 0.35 if sl_sw else entry * 0.015
        min_sd = max(entry * 0.015, a5 * 3.0 if a5 > 0 else 0)
        sd = max(min_sd, min(sd, entry * 0.025))
        sl = entry + sd
    pa, pb = [], []
    for i in range(2, n - 2):
        try:
            hi = candle_values(h1[i])[1]; li = candle_values(h1[i])[2]
            if hi > candle_values(h1[i-1])[1] and hi > candle_values(h1[i-2])[1] and hi > candle_values(h1[i+1])[1] and hi > candle_values(h1[i+2])[1]:
                if hi > entry: pa.append(hi)
            if li < candle_values(h1[i-1])[2] and li < candle_values(h1[i-2])[2] and li < candle_values(h1[i+1])[2] and li < candle_values(h1[i+2])[2]:
                if li < entry: pb.append(li)
        except: continue
    if direction == "LONG":
        pa.sort()
        c = [p for p in pa if (p - entry) >= sd * 1.0][:3]
        tp1 = c[0] if len(c) > 0 else entry + sd * 1.5
        tp2 = c[1] if len(c) > 1 else max(entry + sd * 2.5, tp1 + sd * 0.8)
        tp3 = c[2] if len(c) > 2 else max(entry + sd * 3.5, tp2 + sd * 0.8)
        if tp1 < entry + sd * 1.2: tp1 = entry + sd * 1.2
        if tp2 < tp1 + sd * 0.5: tp2 = tp1 + sd * 1.0
        if tp3 < tp2 + sd * 0.5: tp3 = tp2 + sd * 1.0
        if not (sl < entry < tp1 < tp2 < tp3): return None
    else:
        pb.sort(reverse=True)
        c = [p for p in pb if (entry - p) >= sd * 1.0][:3]
        tp1 = c[0] if len(c) > 0 else entry - sd * 1.5
        tp2 = c[1] if len(c) > 1 else min(entry - sd * 2.5, tp1 - sd * 0.8)
        tp3 = c[2] if len(c) > 2 else min(entry - sd * 3.5, tp2 - sd * 0.8)
        if tp1 > entry - sd * 1.2: tp1 = entry - sd * 1.2
        if tp2 > tp1 - sd * 0.5: tp2 = tp1 - sd * 1.0
        if tp3 > tp2 - sd * 0.5: tp3 = tp2 - sd * 1.0
        if not (sl > entry > tp1 > tp2 > tp3): return None
    rr1 = abs(tp1 - entry) / abs(entry - sl)
    rr2 = abs(tp2 - entry) / abs(entry - sl)
    rr3 = abs(tp3 - entry) / abs(entry - sl)
    return {"entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp3, "risk": abs(entry - sl), "rr": f"1:{rr1:.2f}/1:{rr2:.2f}/1:{rr3:.2f}", "trail_mode": "BREAKEVEN_AT_TP1_THEN_ATR", "trail_atr_mult": 2.0, "trail_bar_count": 10, "breakeven_at_tp1": True, "sl_source": "swing" if sl_sw else "atr", "tp_source": "pivot" if c else "r_multiple"}

def _calc_amd_levels(h1, m5, direction, entry):
    base = _calc_trend_levels(h1, m5, direction, entry)
    if not base: return None
    r = base["risk"]; sl = base["sl"]
    if direction == "LONG":
        tp1 = entry + r * 2.0; tp2 = entry + r * 3.0; tp3 = entry + r * 4.0
        if not (sl < entry < tp1 < tp2 < tp3): return None
    else:
        tp1 = entry - r * 2.0; tp2 = entry - r * 3.0; tp3 = entry - r * 4.0
        if not (sl > entry > tp1 > tp2 > tp3): return None
    return {**base, "tp1": tp1, "tp2": tp2, "tp3": tp3, "rr": "1:2/1:3/1:4"}
def _calc_range_levels(h1, m5, direction, entry):
    """SL/TP for RANGE_TRADING v2"""
    if len(h1) < 55:
        return None

    h1c = h1[:-1]
    range_candles = h1c[-50:]
    r_high = max(highs(range_candles))
    r_low = min(lows(range_candles))

    if r_low <= 0 or r_high <= r_low:
        return None

    rng = r_high - r_low
    a1 = atr(h1, 14)
    if a1 <= 0:
        return None

    buf = a1 * 0.5

    if direction == "LONG":
        sl = r_low - buf
        risk = entry - sl
        if risk <= 0 or risk > entry * 0.05:
            return None
        tp1 = r_low + rng * 0.4
        tp2 = r_low + rng * 0.7
        tp3 = r_high - buf * 0.5
        if not (sl < entry < tp1 < tp2 < tp3):
            return None
    else:
        sl = r_high + buf
        risk = sl - entry
        if risk <= 0 or risk > entry * 0.05:
            return None
        tp1 = r_high - rng * 0.4
        tp2 = r_high - rng * 0.7
        tp3 = r_low + buf * 0.5
        if not (sl > entry > tp1 > tp2 > tp3):
            return None

    return {
        "entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp3,
        "risk": risk,
        "rr": "1:1.5/1:2.5/1:4.0",
        "trail_mode": "BREAKEVEN_AT_TP1",
        "breakeven_at_tp1": True,
        "sl_source": "range_boundary",
        "tp_source": "range_opposite",
        "range_high": r_high,
        "range_low": r_low,
    }
def _calc_bb_reversion_levels(h1, m5, direction, entry):
    up, md, lo = bollinger_bands(h1, 20, 2.0); a1 = atr(h1, 14)
    if up <= 0 or lo <= 0 or a1 <= 0: return None
    buf = a1 * 0.5
    if direction == "LONG":
        sl = lo - buf; r = entry - sl
        if r <= 0: return None
        tp1, tp2, tp3 = md, up, up + buf
        if not (sl < entry < tp1 < tp2 < tp3): return None
        if r / entry > 0.05: return None
    else:
        sl = up + buf; r = sl - entry
        if r <= 0: return None
        tp1, tp2, tp3 = md, lo, lo - buf
        if not (sl > entry > tp1 > tp2 > tp3): return None
        if r / entry > 0.05: return None
    return {"entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp3, "risk": r, "rr": "BB_BASED", "trail_mode": "BREAKEVEN_AT_TP1", "breakeven_at_tp1": True, "bb_upper": up, "bb_mid": md, "bb_lower": lo}

def _calc_fast_trend_levels(h1, m5, direction, entry):
    base = _calc_trend_levels(h1, m5, direction, entry)
    if not base: return None
    r = base["risk"]; sl = base["sl"]
    if direction == "LONG":
        tp1 = entry + r * 1.0; tp2 = entry + r * 1.8; tp3 = entry + r * 2.5
        if not (sl < entry < tp1 < tp2 < tp3): return None
    else:
        tp1 = entry - r * 1.0; tp2 = entry - r * 1.8; tp3 = entry - r * 2.5
        if not (sl > entry > tp1 > tp2 > tp3): return None
    return {**base, "tp1": tp1, "tp2": tp2, "tp3": tp3, "rr": "1:1.0/1:1.8/1:2.5"}

def target_reachable(levels, h1, direction):
    entry = safe_float(levels.get("entry")); tp1 = safe_float(levels.get("tp1"))
    if entry <= 0 or tp1 <= 0 or direction not in ("LONG", "SHORT"): return False
    rec = h1[-25:] if len(h1) > 25 else h1
    if len(rec) < 6: return True
    hs, ls = highs(rec), lows(rec)
    piv = []; s = 2; end = len(rec) - s
    for i in range(s, end):
        if all(hs[i] > hs[i-j] for j in range(1, s+1)) and all(hs[i] >= hs[i+j] for j in range(1, s+1)):
            piv.append(("HIGH", hs[i]))
        if all(ls[i] < ls[i-j] for j in range(1, s+1)) and all(ls[i] <= ls[i+j] for j in range(1, s+1)):
            piv.append(("LOW", ls[i]))
    if direction == "LONG":
        return not [p for k, p in piv if k == "HIGH" and entry < p < tp1]
    return not [p for k, p in piv if k == "LOW" and tp1 < p < entry]

# ==================== NO TRADE / HELPERS ====================
def no_trade(reason, daily="RANGE", h4="RANGE", h1="RANGE", direction=None, diagnostics=None, metrics=None, btc=None):
    r = {"signal": "NO_TRADE", "direction": direction, "score": 0, "quality": "LOW", "reason": reason,
         "strategies": [n for n, s in (diagnostics or {}).items() if s == "VALID" or s.startswith("HIGH_FAIL:")],
         "strategy": None, "strategy_diagnostics": diagnostics or {}, "daily": daily, "4h": h4, "1h": h1}
    if metrics: r.update(metrics)
    if btc:
        r["btc_dir"] = btc.get("h4", "RANGE")
        r["btc_adx"] = round(float(btc.get("adx_h4", 0.0)), 2)
        if direction in ("LONG", "SHORT"):
            e = "BULLISH" if direction == "LONG" else "BEARISH"
            bh = btc.get("h4", "RANGE")
            r["btc_relation"] = "ALIGNED" if bh == e else "OPPOSED" if bh in ("BULLISH", "BEARISH") else "NEUTRAL"
        else:
            r["btc_relation"] = "NEUTRAL"
    return r

def direction_from_tf(cs):
    if not cs or len(cs) < 30: return "RANGE"
    try:
        d = market_structure(cs)
        return d if d in ("BULLISH", "BEARISH", "RANGE") else "RANGE"
    except:
        return "RANGE"

def run_strategy(name, h1, m15, m5, direction):
    if name == "SINA_STRATEGY": return detect_sina_strategy(h1, m15, m5, direction)
    if name == "HAJRA_STRATEGY": return detect_hajra_strategy(h1, m15, m5, direction)
    if name == "TREND_FOLLOWING": return {"valid": False, "reason": "DISABLED"}
    if name == "PULLBACK": return {"valid": False, "reason": "DISABLED"}
    if name == "BREAKOUT": return {"valid": False, "reason": "DISABLED"}
    if name == "REVERSAL": return {"valid": False, "reason": "DISABLED"}
    if strategy == "RANGE_TRADING": return _calc_range_levels(h1, m5, direction, entry)
    if name == "BB_REVERSION": return {"valid": False, "reason": "DISABLED"}
    if name == "FAST_TREND": return {"valid": False, "reason": "DISABLED"}
    if name == "SR_BREAKOUT": return {"valid": False, "reason": "DISABLED"}
    if name == "SR_REJECTION": return {"valid": False, "reason": "DISABLED"}
    if name == "AMD_STRATEGY": return {"valid": False, "reason": "DISABLED"}
    return {"valid": False, "reason": "UNKNOWN_STRATEGY"}

# ==================== MAIN ENGINE ====================
def generate_signal(daily, h4, h1, m15, m5, btc_context=None):
    d = closed(daily); h4c = closed(h4); h1c = closed(h1); m15c = closed(m15); m5c = closed(m5)
    if btc_context is None:
        btc_context = {"daily": "RANGE", "h4": "RANGE", "h1": "RANGE", "m15": "RANGE", "adx_h1": 0.0, "adx_h4": 0.0, "adx_daily": 0.0, "adx_m15": 0.0}
    if min(len(d), len(h4c), len(h1c), len(m15c), len(m5c)) < 50:
        return no_trade("INSUFFICIENT_DATA", btc=btc_context)
    daily_dir = direction_from_tf(d)
    h4_dir = direction_from_tf(h4c)
    h1_dir = direction_from_tf(h1c)
    rsi15 = round(rsi(m15c), 2)
    adx1 = round(adx(h1c), 2)
    adx15 = round(adx(m15c), 2)
    h4_adx = adx(h4c)
    vol = volume_spike(m15c, 1.50, 20)
    strategy_names = ["SINA_STRATEGY", "HAJRA_STRATEGY", "RANGE_TRADING"]
    logger.info("REGIME_SWITCH | MARKET | SINA+HAJRA ENABLED (ADX=%.1f)", adx1)
    diagnostics = {}
    metrics = {"15m_rsi": rsi15, "adx_1h": adx1, "adx_15m": adx15, "mtf_confirmation": False, "volume_spike": bool(vol), "confirmation": False}
    strategy_results = []
    for sn in strategy_names:
        best = None; best_dir = None; dir_results = {}
        for direction in ("LONG", "SHORT"):
            try:
                if sn in ("SINA_STRATEGY", "HAJRA_STRATEGY"):
                    r = run_strategy(sn, h1, m15, m5, direction)
                else:
                    r = run_strategy(sn, h1c, m15c, m5c, direction)
            except Exception as exc:
                logger.exception("Strategy %s error", sn)
                r = {"valid": False, "reason": f"ERROR_{type(exc).__name__}"}
            if r.get("valid") and not context_allows(sn, daily_dir, h4_dir, direction, h4_adx):
                r["_htf_blocked"] = True
            dir_results[direction] = r
            if r.get("valid") and not r.get("_htf_blocked"):
                if best is None or r.get("score", 0) > best.get("score", 0):
                    best = r; best_dir = direction
        if best is not None:
            diagnostics[sn] = "VALID"
            strategy_results.append((sn, best_dir, best))
        else:
            reasons = []
            for dirn, res in dir_results.items():
                rr = res.get("reason", "UNKNOWN")
                if res.get("_htf_blocked"): rr = f"{rr}|HTF_CONTEXT"
                reasons.append(f"{dirn}:{rr}")
            diagnostics[sn] = "FAIL:" + "|".join(reasons)
    diag_dir = None
    if strategy_results: diag_dir = strategy_results[0][1]
    elif h1_dir == "BULLISH": diag_dir = "LONG"
    elif h1_dir == "BEARISH": diag_dir = "SHORT"
    if diag_dir:
        metrics["mtf_confirmation"] = bool(_mtf_basic(m15c, diag_dir))
        metrics["confirmation"] = bool(entry_trigger_5m(m5c, diag_dir))
    if not strategy_results:
        return no_trade("NO_VALID_STRATEGY", daily_dir, h4_dir, h1_dir, None, diagnostics, metrics, btc=btc_context)
    priority = {"HAJRA_STRATEGY": 10, "SINA_STRATEGY": 9, "RANGE_TRADING": 9,
            "AMD_STRATEGY": 8, "SR_BREAKOUT": 7, "BREAKOUT": 6, "SR_REJECTION": 5,
            "BB_REVERSION": 5, "FAST_TREND": 4, "REVERSAL": 2}
    high_candidates = []; rejection_reasons = []
    for sn, direction, candidate in strategy_results:
        score = int(candidate.get("score", 0))
        expected = "BULLISH" if direction == "LONG" else "BEARISH"
        sd = sum(1 for n, od, _ in strategy_results if od == direction and n != sn)
        if sd >= 1: score += 2
        if daily_dir == expected: score += 2
        if h4_dir == expected: score += 1
        elif h4_dir == "RANGE": score += 1
        cm = dict(metrics)
        cm["mtf_confirmation"] = bool(_mtf_basic(m15c, direction))
        cm["confirmation"] = bool(entry_trigger_5m(m5c, direction))
        if sn == "SINA_STRATEGY":
            high = score >= 9 and cm["confirmation"]
        elif sn == "HAJRA_STRATEGY":
            high = score >= 9 and cm["confirmation"]
        elif sn == "RANGE_TRADING":
            high = score >= 8 and cm["confirmation"]
        else:
            high = False
        else:
            high = False
        if not high:
            failed = []
            min_score = {"SINA_STRATEGY": 9, "HAJRA_STRATEGY": 9, "RANGE_TRADING": 8}.get(sn, 999)
            if score < min_score: failed.append(f"SCORE={score}<{min_score}")
            if not cm["confirmation"]: failed.append("NO_5M_CONFIRMATION")
            diagnostics[sn] = "HIGH_FAIL:" + "|".join(failed) if failed else "HIGH_FAIL:UNKNOWN"
            rejection_reasons.append("SIGNAL_QUALITY_TOO_LOW")
            continue
        levels = calculate_trade_levels(h1c, m5c, direction, sn)
        if not levels:
            diagnostics[sn] = "HIGH_FAIL:INVALID_TRADE_LEVELS"
            rejection_reasons.append("INVALID_TRADE_LEVELS")
            continue
        if not target_reachable(levels, h1c, direction):
            diagnostics[sn] = "HIGH_FAIL:TP1_BLOCKED"
            rejection_reasons.append("TP1_BLOCKED")
            continue
        high_candidates.append({"strategy": sn, "direction": direction, "score": score, "levels": levels, "metrics": cm, "priority": priority.get(sn, 0)})
    if not high_candidates:
        if "TP1_BLOCKED" in rejection_reasons: fr = "TP1_BLOCKED"
        elif "INVALID_TRADE_LEVELS" in rejection_reasons: fr = "INVALID_TRADE_LEVELS"
        else: fr = "SIGNAL_QUALITY_TOO_LOW"
        return no_trade(fr, daily_dir, h4_dir, h1_dir, None, diagnostics, metrics, btc=btc_context)
    high_candidates.sort(key=lambda x: (x["score"], x["priority"]), reverse=True)
    selected = high_candidates[0]
    btc_status = btc_filter(selected["direction"], btc_context, selected["strategy"])
    if btc_status == "BLOCK":
        for s in list(diagnostics.keys()):
            if diagnostics[s] == "VALID": diagnostics[s] = "HIGH_FAIL:BTC_OPPOSES"
        return no_trade("BTC_OPPOSES", daily_dir, h4_dir, h1_dir, selected["direction"], diagnostics, metrics, btc=btc_context)
    expected_dir = "BULLISH" if selected["direction"] == "LONG" else "BEARISH"
    btc_h4 = btc_context.get("h4", "RANGE")
    btc_relation = "ALIGNED" if btc_h4 == expected_dir else "OPPOSED" if btc_h4 in ("BULLISH", "BEARISH") else "NEUTRAL"
    return {"signal": selected["direction"], "direction": selected["direction"], "score": min(selected["score"], 12), "quality": "HIGH",
            "reason": f"VALID_{selected['strategy']}", "strategies": [i["strategy"] for i in high_candidates if i["direction"] == selected["direction"]],
            "strategy": selected["strategy"], "strategy_diagnostics": diagnostics, "daily": daily_dir, "4h": h4_dir, "1h": h1_dir,
            "15m_rsi": rsi15, "adx_1h": adx1, "adx_15m": adx15, "mtf_confirmation": bool(selected["metrics"]["mtf_confirmation"]),
            "volume_spike": bool(selected["metrics"]["volume_spike"]), "confirmation": bool(selected["metrics"]["confirmation"]),
            "btc_warning": btc_status == "WARN", "btc_dir": btc_h4, "btc_adx": round(float(btc_context.get("adx_h4", 0.0)), 2),
            "btc_relation": btc_relation, **selected["levels"]}

analyze = generate_signal
get_signal = generate_signal
