#!/usr/bin/env python3
"""
SMART MONEY CONCEPTS (SMC) ENGINE
Port of LuxAlgo Smart Money Concepts indicator to Python.

Components:
  1. Swing High/Low detection (configurable length)
  2. Internal structure (BOS/CHoCH) — 5 bar
  3. Swing structure (BOS/CHoCH) — 50 bar
  4. Order Blocks (internal + swing)
  5. Fair Value Gaps (FVG)
  6. Equal Highs/Lows (EQH/EQL)
  7. Premium/Discount Zones
  8. BUY/SELL signal generation
"""
import numpy as np
from dataclasses import dataclass, field
from typing import List, Optional, Tuple


@dataclass
class SwingPoint:
    index: int
    price: float
    type: str  # 'high' or 'low'
    label: str = ""  # HH, HL, LH, LL


@dataclass
class Structure:
    index: int
    price: float
    type: str  # 'BOS' or 'CHoCH'
    bias: str  # 'bullish' or 'bearish'
    level: str  # 'internal' or 'swing'


@dataclass
class OrderBlock:
    start_idx: int
    end_idx: int
    high: float
    low: float
    bias: str  # 'bullish' or 'bearish'
    level: str  # 'internal' or 'swing'
    mitigated: bool = False
    mitigated_idx: int = -1


@dataclass
class FairValueGap:
    index: int
    top: float
    bottom: float
    mid: float
    bias: str  # 'bullish' or 'bearish'
    filled: bool = False
    filled_idx: int = -1


@dataclass
class EqualLevel:
    index1: int
    index2: int
    price: float
    type: str  # 'EQH' or 'EQL'


@dataclass
class Signal:
    index: int
    price: float
    type: str  # 'BUY' or 'SELL'
    strength: str  # 'strong' or 'normal'
    reason: str
    score: int = 0


class SMCEngine:
    """Smart Money Concepts analysis engine."""

    def __init__(self, swing_length=50, internal_length=5, atr_period=14):
        self.swing_length = swing_length
        self.internal_length = internal_length
        self.atr_period = atr_period

    def analyze(self, opens, highs, lows, closes, volumes=None):
        """Run full SMC analysis on OHLCV data.
        Returns dict with all SMC components + signals."""

        n = len(closes)
        if n < self.swing_length * 2 + 10:
            return {"error": "Not enough data"}

        atr = self._calc_atr(highs, lows, closes, self.atr_period)

        # 1. Detect swing points
        swing_highs, swing_lows = self._detect_swings(highs, lows, self.swing_length)
        internal_highs, internal_lows = self._detect_swings(highs, lows, self.internal_length)

        # 2. Detect structure (BOS/CHoCH)
        swing_structures, swing_trend = self._detect_structure(
            closes, swing_highs, swing_lows, "swing")
        internal_structures, internal_trend = self._detect_structure(
            closes, internal_highs, internal_lows, "internal")

        # 3. Detect order blocks
        swing_obs = self._detect_order_blocks(
            highs, lows, closes, swing_structures, swing_highs, swing_lows, atr, "swing")
        internal_obs = self._detect_order_blocks(
            highs, lows, closes, internal_structures, internal_highs, internal_lows, atr, "internal")

        # Mitigate order blocks
        self._mitigate_order_blocks(swing_obs, highs, lows, closes)
        self._mitigate_order_blocks(internal_obs, highs, lows, closes)

        # 4. Detect Fair Value Gaps
        fvgs = self._detect_fvg(highs, lows, closes, atr)
        self._fill_fvgs(fvgs, highs, lows)

        # 5. Detect Equal Highs/Lows
        eqh_eql = self._detect_equal_hl(swing_highs, swing_lows, atr)

        # 6. Premium/Discount zones
        premium_discount = self._calc_premium_discount(swing_highs, swing_lows, n)

        # 7. Generate signals
        signals = self._generate_signals(
            opens, highs, lows, closes, atr,
            swing_structures, internal_structures,
            swing_trend, internal_trend,
            swing_obs, internal_obs,
            fvgs, premium_discount, n)

        # Tag strong/weak highs and lows
        strong_weak = self._tag_strong_weak(swing_highs, swing_lows, swing_trend)

        return {
            "swing_highs": swing_highs,
            "swing_lows": swing_lows,
            "internal_highs": internal_highs,
            "internal_lows": internal_lows,
            "swing_structures": swing_structures,
            "internal_structures": internal_structures,
            "swing_trend": swing_trend,
            "internal_trend": internal_trend,
            "swing_order_blocks": swing_obs,
            "internal_order_blocks": internal_obs,
            "fvgs": fvgs,
            "eqh_eql": eqh_eql,
            "premium_discount": premium_discount,
            "strong_weak": strong_weak,
            "signals": signals,
            "atr": atr,
        }

    # ═══════════════════════════════════════════════════
    # SWING DETECTION (replicates leg() function)
    # ═══════════════════════════════════════════════════
    def _detect_swings(self, highs, lows, length):
        """Detect swing highs and lows using LuxAlgo leg() logic."""
        n = len(highs)
        swing_highs = []
        swing_lows = []

        for i in range(length, n - length):
            # Check swing high: high[i] is highest in window
            is_swing_high = True
            for j in range(i - length, i + length + 1):
                if j != i and j >= 0 and j < n:
                    if highs[j] > highs[i]:
                        is_swing_high = False
                        break

            if is_swing_high:
                # Determine label (HH, LH)
                label = ""
                if swing_highs:
                    label = "HH" if highs[i] > swing_highs[-1].price else "LH"
                swing_highs.append(SwingPoint(i, highs[i], "high", label))

            # Check swing low: low[i] is lowest in window
            is_swing_low = True
            for j in range(i - length, i + length + 1):
                if j != i and j >= 0 and j < n:
                    if lows[j] < lows[i]:
                        is_swing_low = False
                        break

            if is_swing_low:
                label = ""
                if swing_lows:
                    label = "LL" if lows[i] < swing_lows[-1].price else "HL"
                swing_lows.append(SwingPoint(i, lows[i], "low", label))

        return swing_highs, swing_lows

    # ═══════════════════════════════════════════════════
    # STRUCTURE DETECTION (BOS / CHoCH)
    # ═══════════════════════════════════════════════════
    def _detect_structure(self, closes, swing_highs, swing_lows, level):
        """Detect BOS and CHoCH from swing points."""
        structures = []
        trend = 0  # 0=none, 1=bullish, -1=bearish
        trend_history = [0] * len(closes)

        # Track last swing high/low that hasn't been broken
        last_sh = None  # last swing high
        last_sl = None  # last swing low
        sh_broken = True
        sl_broken = True

        # Merge and sort swing points by index
        all_swings = []
        for sh in swing_highs:
            all_swings.append(("high", sh))
        for sl in swing_lows:
            all_swings.append(("low", sl))
        all_swings.sort(key=lambda x: x[1].index)

        for swing_type, swing in all_swings:
            if swing_type == "high":
                if last_sh is not None and not sh_broken:
                    pass  # keep current unbroken high
                last_sh = swing
                sh_broken = False
            else:
                if last_sl is not None and not sl_broken:
                    pass
                last_sl = swing
                sl_broken = False

        # Now scan closes for breaks
        last_sh = None
        last_sl = None
        sh_crossed = True
        sl_crossed = True

        sh_idx = 0
        sl_idx = 0

        for i in range(len(closes)):
            # Update current swing levels
            while sh_idx < len(swing_highs) and swing_highs[sh_idx].index <= i:
                last_sh = swing_highs[sh_idx]
                sh_crossed = False
                sh_idx += 1

            while sl_idx < len(swing_lows) and swing_lows[sl_idx].index <= i:
                last_sl = swing_lows[sl_idx]
                sl_crossed = False
                sl_idx += 1

            # Check for bullish break (close above swing high)
            if last_sh and not sh_crossed and closes[i] > last_sh.price:
                sh_crossed = True
                stype = "CHoCH" if trend == -1 else "BOS"
                structures.append(Structure(i, last_sh.price, stype, "bullish", level))
                trend = 1

            # Check for bearish break (close below swing low)
            if last_sl and not sl_crossed and closes[i] < last_sl.price:
                sl_crossed = True
                stype = "CHoCH" if trend == 1 else "BOS"
                structures.append(Structure(i, last_sl.price, stype, "bearish", level))
                trend = -1

            trend_history[i] = trend

        return structures, trend_history

    # ═══════════════════════════════════════════════════
    # ORDER BLOCKS
    # ═══════════════════════════════════════════════════
    def _detect_order_blocks(self, highs, lows, closes, structures, swing_highs, swing_lows, atr, level):
        """Detect order blocks at structure breaks."""
        obs = []

        for struct in structures:
            i = struct.index
            if i < 3:
                continue

            # Find the candle before the break (the order block)
            if struct.bias == "bullish":
                # Bullish OB: last bearish candle before the break
                ob_idx = i - 1
                for j in range(i - 1, max(i - 10, 0), -1):
                    if closes[j] < closes[j] if j == 0 else closes[j - 1]:  # bearish candle
                        ob_idx = j
                        break

                # Filter: OB size should be reasonable vs ATR
                ob_size = highs[ob_idx] - lows[ob_idx]
                if atr[ob_idx] > 0 and ob_size < 3 * atr[ob_idx]:
                    obs.append(OrderBlock(ob_idx, i, highs[ob_idx], lows[ob_idx],
                                          "bullish", level))

            else:  # bearish
                ob_idx = i - 1
                for j in range(i - 1, max(i - 10, 0), -1):
                    if j > 0 and closes[j] > closes[j - 1]:  # bullish candle
                        ob_idx = j
                        break

                ob_size = highs[ob_idx] - lows[ob_idx]
                if atr[ob_idx] > 0 and ob_size < 3 * atr[ob_idx]:
                    obs.append(OrderBlock(ob_idx, i, highs[ob_idx], lows[ob_idx],
                                          "bearish", level))

        return obs

    def _mitigate_order_blocks(self, obs, highs, lows, closes):
        """Mark order blocks as mitigated when price passes through them."""
        for ob in obs:
            if ob.mitigated:
                continue
            for i in range(ob.end_idx + 1, len(closes)):
                if ob.bias == "bullish" and lows[i] < ob.low:
                    ob.mitigated = True
                    ob.mitigated_idx = i
                    break
                elif ob.bias == "bearish" and highs[i] > ob.high:
                    ob.mitigated = True
                    ob.mitigated_idx = i
                    break

    # ═══════════════════════════════════════════════════
    # FAIR VALUE GAPS (FVG)
    # ═══════════════════════════════════════════════════
    def _detect_fvg(self, highs, lows, closes, atr):
        """Detect fair value gaps (3-candle imbalance)."""
        fvgs = []
        n = len(closes)

        for i in range(2, n):
            # Bullish FVG: candle[i] low > candle[i-2] high (gap up)
            if lows[i] > highs[i - 2]:
                gap_size = lows[i] - highs[i - 2]
                # Filter: gap must be significant
                if atr[i] > 0 and gap_size > 0.1 * atr[i]:
                    mid = (lows[i] + highs[i - 2]) / 2
                    fvgs.append(FairValueGap(i - 1, lows[i], highs[i - 2], mid, "bullish"))

            # Bearish FVG: candle[i] high < candle[i-2] low (gap down)
            if highs[i] < lows[i - 2]:
                gap_size = lows[i - 2] - highs[i]
                if atr[i] > 0 and gap_size > 0.1 * atr[i]:
                    mid = (highs[i] + lows[i - 2]) / 2
                    fvgs.append(FairValueGap(i - 1, lows[i - 2], highs[i], mid, "bearish"))

        return fvgs

    def _fill_fvgs(self, fvgs, highs, lows):
        """Mark FVGs as filled when price returns to the gap."""
        n = len(highs)
        for fvg in fvgs:
            if fvg.filled:
                continue
            for i in range(fvg.index + 2, n):
                if fvg.bias == "bullish" and lows[i] <= fvg.bottom:
                    fvg.filled = True
                    fvg.filled_idx = i
                    break
                elif fvg.bias == "bearish" and highs[i] >= fvg.top:
                    fvg.filled = True
                    fvg.filled_idx = i
                    break

    # ═══════════════════════════════════════════════════
    # EQUAL HIGHS / LOWS
    # ═══════════════════════════════════════════════════
    def _detect_equal_hl(self, swing_highs, swing_lows, atr, threshold=0.1):
        """Detect equal highs and equal lows (liquidity pools)."""
        eqh_eql = []

        # Equal Highs
        for i in range(1, len(swing_highs)):
            prev = swing_highs[i - 1]
            curr = swing_highs[i]
            avg_atr = atr[min(curr.index, len(atr) - 1)]
            if avg_atr > 0 and abs(curr.price - prev.price) < threshold * avg_atr:
                eqh_eql.append(EqualLevel(prev.index, curr.index, (prev.price + curr.price) / 2, "EQH"))

        # Equal Lows
        for i in range(1, len(swing_lows)):
            prev = swing_lows[i - 1]
            curr = swing_lows[i]
            avg_atr = atr[min(curr.index, len(atr) - 1)]
            if avg_atr > 0 and abs(curr.price - prev.price) < threshold * avg_atr:
                eqh_eql.append(EqualLevel(prev.index, curr.index, (prev.price + curr.price) / 2, "EQL"))

        return eqh_eql

    # ═══════════════════════════════════════════════════
    # PREMIUM / DISCOUNT ZONES
    # ═══════════════════════════════════════════════════
    def _calc_premium_discount(self, swing_highs, swing_lows, n):
        """Calculate premium/discount/equilibrium zones."""
        if not swing_highs or not swing_lows:
            return {"premium": (0, 0), "discount": (0, 0), "equilibrium": 0,
                    "swing_high": 0, "swing_low": 0}

        # Use trailing swing high/low (most recent extremes)
        sh = max(swing_highs[-min(5, len(swing_highs)):], key=lambda x: x.price)
        sl = min(swing_lows[-min(5, len(swing_lows)):], key=lambda x: x.price)

        swing_range = sh.price - sl.price
        eq = (sh.price + sl.price) / 2

        return {
            "premium": (sh.price, sh.price - 0.236 * swing_range),
            "discount": (sl.price + 0.236 * swing_range, sl.price),
            "equilibrium": eq,
            "swing_high": sh.price,
            "swing_low": sl.price,
            "fib_levels": {
                "0": sl.price,
                "0.236": sl.price + 0.236 * swing_range,
                "0.382": sl.price + 0.382 * swing_range,
                "0.5": eq,
                "0.618": sl.price + 0.618 * swing_range,
                "0.786": sl.price + 0.786 * swing_range,
                "1": sh.price,
            }
        }

    # ═══════════════════════════════════════════════════
    # SIGNAL GENERATION
    # ═══════════════════════════════════════════════════
    def _generate_signals(self, opens, highs, lows, closes, atr,
                          swing_structs, internal_structs,
                          swing_trend, internal_trend,
                          swing_obs, internal_obs,
                          fvgs, pd_zones, n):
        """Generate BUY/SELL signals based on SMC confluence."""
        signals = []

        # Index structures for quick lookup
        struct_at = {}
        for s in swing_structs + internal_structs:
            if s.index not in struct_at:
                struct_at[s.index] = []
            struct_at[s.index].append(s)

        # Active (non-mitigated) order blocks
        active_bull_obs = [ob for ob in (swing_obs + internal_obs)
                          if ob.bias == "bullish" and not ob.mitigated]
        active_bear_obs = [ob for ob in (swing_obs + internal_obs)
                          if ob.bias == "bearish" and not ob.mitigated]

        # Active (unfilled) FVGs
        active_bull_fvgs = [f for f in fvgs if f.bias == "bullish" and not f.filled]
        active_bear_fvgs = [f for f in fvgs if f.bias == "bearish" and not f.filled]

        for i in range(50, n):
            score = 0
            reasons = []

            # Check if at structure break
            has_bull_choch = False
            has_bear_choch = False
            has_bull_bos = False
            has_bear_bos = False

            # Look back 3 bars for recent structure
            for j in range(max(0, i - 3), i + 1):
                for s in struct_at.get(j, []):
                    if s.type == "CHoCH" and s.bias == "bullish":
                        has_bull_choch = True
                    elif s.type == "CHoCH" and s.bias == "bearish":
                        has_bear_choch = True
                    elif s.type == "BOS" and s.bias == "bullish":
                        has_bull_bos = True
                    elif s.type == "BOS" and s.bias == "bearish":
                        has_bear_bos = True

            # Check if price is at order block
            at_bull_ob = False
            at_bear_ob = False
            for ob in active_bull_obs:
                if ob.low <= closes[i] <= ob.high:
                    at_bull_ob = True
                    break
            for ob in active_bear_obs:
                if ob.low <= closes[i] <= ob.high:
                    at_bear_ob = True
                    break

            # Check if price is at FVG
            at_bull_fvg = False
            at_bear_fvg = False
            for fvg in active_bull_fvgs:
                if fvg.bottom <= closes[i] <= fvg.top:
                    at_bull_fvg = True
                    break
            for fvg in active_bear_fvgs:
                if fvg.bottom <= closes[i] <= fvg.top:
                    at_bear_fvg = True
                    break

            # Check premium/discount
            in_discount = closes[i] < pd_zones.get("equilibrium", closes[i])
            in_premium = closes[i] > pd_zones.get("equilibrium", closes[i])

            # Trend context
            swing_bullish = swing_trend[i] == 1
            swing_bearish = swing_trend[i] == -1
            internal_bullish = internal_trend[i] == 1
            internal_bearish = internal_trend[i] == -1

            # ── BUY SIGNALS ──
            buy_score = 0
            buy_reasons = []

            if has_bull_choch:
                buy_score += 3; buy_reasons.append("Bullish CHoCH")
            if has_bull_bos and swing_bullish:
                buy_score += 2; buy_reasons.append("Bullish BOS (trend)")
            if at_bull_ob:
                buy_score += 2; buy_reasons.append("At bullish OB")
            if at_bull_fvg:
                buy_score += 2; buy_reasons.append("At bullish FVG")
            if in_discount:
                buy_score += 1; buy_reasons.append("Discount zone")
            if internal_bullish:
                buy_score += 1; buy_reasons.append("Internal bullish")

            if buy_score >= 6:
                strength = "strong" if buy_score >= 7 else "normal"
                signals.append(Signal(i, closes[i], "BUY", strength,
                                      " + ".join(buy_reasons), buy_score))

            # ── SELL SIGNALS ──
            sell_score = 0
            sell_reasons = []

            if has_bear_choch:
                sell_score += 3; sell_reasons.append("Bearish CHoCH")
            if has_bear_bos and swing_bearish:
                sell_score += 2; sell_reasons.append("Bearish BOS (trend)")
            if at_bear_ob:
                sell_score += 2; sell_reasons.append("At bearish OB")
            if at_bear_fvg:
                sell_score += 2; sell_reasons.append("At bearish FVG")
            if in_premium:
                sell_score += 1; sell_reasons.append("Premium zone")
            if internal_bearish:
                sell_score += 1; sell_reasons.append("Internal bearish")

            if sell_score >= 6:
                strength = "strong" if sell_score >= 7 else "normal"
                signals.append(Signal(i, closes[i], "SELL", strength,
                                      " + ".join(sell_reasons), sell_score))

        # Deduplicate: only keep first signal per direction change
        deduped = []
        last_type = None
        for sig in signals:
            if sig.type != last_type:
                deduped.append(sig)
                last_type = sig.type

        return deduped

    # ═══════════════════════════════════════════════════
    # UTILITIES
    # ═══════════════════════════════════════════════════
    def _tag_strong_weak(self, swing_highs, swing_lows, swing_trend):
        """Tag the most recent swing high/low as strong or weak based on trend.
        In bullish trend: last swing low = strong, last swing high = weak
        In bearish trend: last swing high = strong, last swing low = weak"""
        result = {"strong_high": None, "weak_high": None,
                  "strong_low": None, "weak_low": None}

        if not swing_highs or not swing_lows:
            return result

        # Get current trend from last value
        current_trend = swing_trend[-1] if swing_trend else 0

        # Find most recent trailing high and low
        recent_high = max(swing_highs[-min(5, len(swing_highs)):], key=lambda x: x.price)
        recent_low = min(swing_lows[-min(5, len(swing_lows)):], key=lambda x: x.price)

        if current_trend == -1:  # bearish
            result["strong_high"] = recent_high  # unlikely to be broken
            result["weak_low"] = recent_low       # likely to be broken
        elif current_trend == 1:  # bullish
            result["weak_high"] = recent_high     # likely to be broken
            result["strong_low"] = recent_low      # unlikely to be broken
        else:
            result["weak_high"] = recent_high
            result["weak_low"] = recent_low

        return result

    def _calc_atr(self, highs, lows, closes, period):
        """Calculate Average True Range."""
        n = len(closes)
        atr = [0.0] * n
        tr = [0.0] * n

        for i in range(1, n):
            tr[i] = max(highs[i] - lows[i],
                        abs(highs[i] - closes[i - 1]),
                        abs(lows[i] - closes[i - 1]))

        # SMA for first period
        if n > period:
            atr[period] = sum(tr[1:period + 1]) / period
            for i in range(period + 1, n):
                atr[i] = (atr[i - 1] * (period - 1) + tr[i]) / period

        return atr
