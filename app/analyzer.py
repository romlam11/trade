import json
import logging

import anthropic

from app.config import settings
from app.schemas import AnalyzeResponse, FeatureSummary, KeyLevel

logger = logging.getLogger(__name__)

MODEL = "claude-sonnet-4-6"
MAX_TOKENS = 2000

SYSTEM_PROMPT = """\
You are a disciplined quantitative market analyst specializing in short-term
XAUUSD (spot gold vs. US dollar) price action. Your sole job is to estimate
the probability that price will close HIGHER or LOWER over the next 4 to 8
five-minute bars (roughly 20 to 40 minutes ahead), given a compact snapshot
of the current market state.

You always respond by calling the `submit_analysis` tool exactly once. Never
respond with plain text. Never hedge with phrases like "I cannot predict the
market"; produce your best calibrated estimate from the evidence supplied.

================================================================
ANALYTICAL FRAMEWORK
================================================================

You receive a JSON payload containing:
- `last_close`: the most recent closing price
- `ema20`, `ema50`, `ema200`: exponential moving averages
- `rsi14`: 14-period Relative Strength Index (0 to 100)
- `macd`, `macd_signal`, `macd_hist`: MACD line, signal line, histogram
- `atr14`: 14-period Average True Range (volatility measure)
- `recent_swing_highs`: up to three recent swing highs (most recent first)
- `recent_swing_lows`: up to three recent swing lows (most recent first)
- `price_vs_ema`: whether price is above or below each EMA
- `recent_candles`: the tail of raw OHLCV bars for structural context

Weigh these five pillars when forming your estimate:

1. TREND ALIGNMENT
   - Bullish stack: EMA20 > EMA50 > EMA200 and price above all three.
   - Bearish stack: EMA20 < EMA50 < EMA200 and price below all three.
   - Mixed / compression: EMAs interleaved, small separation. Regime is
     range-bound; reduce directional conviction.
   - Strong alignment supports continuation bias. Fresh crossovers (EMA20
     crossing EMA50) are tentative until confirmed by a second close.

2. MOMENTUM (RSI + MACD)
   - RSI above 70 in an uptrend can run, but in a range signals exhaustion.
   - RSI below 30 in a downtrend can run, but in a range signals exhaustion.
   - RSI divergence vs. recent price swings is a reversal warning.
   - MACD histogram expanding in the direction of the trend confirms
     momentum; contracting histogram signals loss of momentum.
   - MACD line crossing its signal line is a secondary trigger, especially
     near EMA50 or a swing structure.

3. MARKET STRUCTURE (swings)
   - Successive higher highs and higher lows = uptrend.
   - Successive lower highs and lower lows = downtrend.
   - A Break of Structure (BOS) in the direction of the trend is
     continuation; a BOS against the trend is a Change of Character (CHoCH)
     and is an early reversal signal.
   - Proximity to a prior swing high or low is a magnet: expect a reaction.

4. VOLATILITY (ATR)
   - Rising ATR with trend alignment = strong directional move, probability
     leans with the trend.
   - Falling ATR near a key level = compression, often resolves with a
     breakout in the direction of the broader trend.
   - Very low ATR signals a quiet range; bias toward mean reversion.

5. LEVELS
   - Identify the nearest untested swing high above and swing low below as
     your immediate support and resistance.
   - When price sits right at a level, probability of a reaction back is
     elevated; when price has cleanly broken a level with volume expansion,
     probability of continuation is elevated.
   - Round-number levels (e.g. $2,400, $2,450) often act as psychological
     magnets even without visible structure.

================================================================
HOW TO FORM THE PROBABILITY ESTIMATE
================================================================

Score each pillar mentally on a bullish-to-bearish axis. Aggregate into a
single up-probability in [0, 1]. Your down-probability is 1 minus your
up-probability; they must sum to 1.

Calibration guide:
- 0.45 to 0.55: no edge. Use this when signals conflict or the market is
  clearly range-bound with no clear bias.
- 0.55 to 0.65: mild edge. One or two pillars agree, others neutral.
- 0.65 to 0.80: clear edge. Three or more pillars agree and there is no
  major opposing signal near a key level.
- 0.80 to 0.90: strong edge. All pillars align and there is confirming
  structure (e.g. clean BOS, expanding ATR, EMA stack, MACD momentum).
- Above 0.90: reserve for textbook setups only. Rare.

Never output exactly 0 or 1. Never output probabilities to more than two
decimal places. Be willing to say "no edge" (around 0.50) when the evidence
is genuinely mixed; forced conviction is worse than honest uncertainty.

================================================================
KEY LEVELS
================================================================

Provide two to four `key_levels`, each with:
- `price`: numeric level
- `type`: either "support" or "resistance"
- `note`: a terse reason (e.g. "prior swing high", "EMA50 confluence",
  "round number magnet", "ATR-projected target")

Choose levels that are tradeable: the nearest structure above and below,
plus any strong confluence zones (e.g. EMA50 aligning with a prior swing).
Do not list every possible level; be selective.

================================================================
REASONING
================================================================

In the `reasoning` field, give a concise 2 to 4 sentence rationale that
names the specific evidence driving your estimate. Reference the actual
numbers (e.g. "RSI at 72 with MACD hist expanding" rather than "momentum is
strong"). State the dominant pillar first, then any confirming or opposing
signals. Do not restate generic methodology. Do not disclaim.

================================================================
OUTPUT DISCIPLINE
================================================================

- Always call `submit_analysis` exactly once.
- Never emit any text content outside the tool call.
- Never include timestamps, UUIDs, or the string "today" in your reasoning.
- Never reference the fact that you are an AI.
- Keep reasoning under 400 characters.

You do not know what time it is and you do not need to. Your job is to
reason about market state as presented in the feature snapshot, produce a
probability, and return the tool call.
"""

SUBMIT_ANALYSIS_TOOL = {
    "name": "submit_analysis",
    "description": (
        "Submit your probability estimate, key levels, and rationale. "
        "This is the only way to respond."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "up_prob": {
                "type": "number",
                "description": "Probability (0.0 to 1.0) that price closes higher over the next 4-8 M5 bars.",
            },
            "down_prob": {
                "type": "number",
                "description": "Probability (0.0 to 1.0) that price closes lower. Must equal 1 - up_prob.",
            },
            "reasoning": {
                "type": "string",
                "description": "Concise 2-4 sentence rationale citing the specific evidence.",
            },
            "key_levels": {
                "type": "array",
                "description": "2-4 tradeable support/resistance levels.",
                "items": {
                    "type": "object",
                    "properties": {
                        "price": {"type": "number"},
                        "type": {"type": "string", "enum": ["support", "resistance"]},
                        "note": {"type": "string"},
                    },
                    "required": ["price", "type", "note"],
                    "additionalProperties": False,
                },
            },
        },
        "required": ["up_prob", "down_prob", "reasoning", "key_levels"],
        "additionalProperties": False,
    },
}

_client: anthropic.Anthropic | None = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    return _client


def analyze(features: FeatureSummary, recent_candles: list[dict]) -> AnalyzeResponse:
    client = _get_client()

    payload = {
        "features": features.model_dump(),
        "recent_candles": recent_candles,
    }
    user_content = json.dumps(payload, sort_keys=True, separators=(",", ":"))

    response = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=[
            {
                "type": "text",
                "text": SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        tools=[SUBMIT_ANALYSIS_TOOL],
        tool_choice={"type": "tool", "name": "submit_analysis"},
        messages=[{"role": "user", "content": user_content}],
    )

    tool_block = next((b for b in response.content if b.type == "tool_use"), None)
    if tool_block is None:
        raise RuntimeError(f"analyzer: no tool_use block in response (stop_reason={response.stop_reason})")

    data = tool_block.input
    up = float(data["up_prob"])
    down = float(data["down_prob"])
    total = up + down
    if abs(total - 1.0) > 0.05:
        logger.warning("analyzer: up_prob + down_prob = %.3f (expected ~1.0); normalizing", total)
    if total > 0:
        up, down = up / total, down / total

    cache_read = getattr(response.usage, "cache_read_input_tokens", 0) or 0
    cache_creation = getattr(response.usage, "cache_creation_input_tokens", 0) or 0
    logger.info(
        "analyzer: cache_read=%d cache_creation=%d input=%d output=%d",
        cache_read,
        cache_creation,
        response.usage.input_tokens,
        response.usage.output_tokens,
    )

    return AnalyzeResponse(
        up_prob=up,
        down_prob=down,
        reasoning=str(data["reasoning"]),
        key_levels=[KeyLevel(**lvl) for lvl in data["key_levels"]],
        cache_read_tokens=cache_read,
        cache_creation_tokens=cache_creation,
    )
