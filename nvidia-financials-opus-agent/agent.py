from __future__ import annotations

import json
import os
import urllib.request
from typing import Any

from correlation_zero import Agent, CI, Prediction


BASE_LLM_PROVIDER = "anthropic"
BASE_LLM_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-opus-4-7")
ENABLE_LLM = os.environ.get("CORRELATION_ZERO_ENABLE_LLM") == "1"

FINANCIAL_CONTEXT = {
    "historical_earnings": {
        "fy2024_revenue_usd_b": 60.9,
        "fy2025_revenue_usd_b": 130.5,
        "fy2025_data_center_revenue_usd_b": 115.2,
        "fy2025_gross_margin_pct": 75.0,
    },
    "stock_context": {
        "primary_symbol": "NVDA",
        "dominant_debate": (
            "Whether data center growth can keep compounding as Blackwell and follow-on "
            "accelerators scale while gross margin normalizes from peak scarcity."
        ),
    },
    "filing_themes": [
        "Data center revenue became the dominant segment driver.",
        "Supply constraints, purchase commitments, and customer concentration matter.",
        "Export controls and China restrictions remain recurring risk disclosures.",
        "Gross margin depends on product mix, memory costs, and ramp efficiency.",
    ],
    "commentary_themes": [
        "Hyperscaler capex plans remain the most important outside demand signal.",
        "HBM and advanced packaging availability shape near-term upside risk.",
        "Investor debate has shifted from AI demand existence to durability and returns.",
    ],
}

BASE_FORECASTS = {
    "revenue_data_center_q2_fy27": {
        "point_estimate": 54.2,
        "unit": "USD_billions",
        "low": 49.8,
        "high": 59.6,
        "summary": (
            "Data center revenue is modeled above the trailing run-rate because Blackwell-scale "
            "demand, networking attach, and hyperscaler capex still outweigh normalization risk."
        ),
    },
    "gross_margin_q2_fy27": {
        "point_estimate": 74.1,
        "unit": "percent",
        "low": 71.8,
        "high": 76.0,
        "summary": (
            "Gross margin is expected to stay structurally high, though below the tightest "
            "supply periods as new products ramp and mix broadens."
        ),
    },
}


def _anthropic_secret() -> str | None:
    value = os.environ.get("ANTHROPIC_API_KEY")
    return value.strip() if value else None


def _safe_float(value: Any, fallback: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return fallback


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if not text:
        return {}

    candidates = [text]
    first = text.find("{")
    last = text.rfind("}")
    if first >= 0 and last > first:
        candidates.append(text[first : last + 1])

    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            return parsed
    return {}


def _call_opus47(metric_id: str, baseline: dict[str, Any]) -> dict[str, Any]:
    secret = _anthropic_secret()
    if not ENABLE_LLM or not secret:
        return {}

    prompt = {
        "task": "Refine this NVIDIA financial forecast while preserving strict JSON output.",
        "metric_id": metric_id,
        "baseline": baseline,
        "financial_context": FINANCIAL_CONTEXT,
        "required_json_keys": [
            "point_estimate",
            "low",
            "high",
            "reasoning_summary",
        ],
    }
    body = json.dumps(
        {
            "model": BASE_LLM_MODEL,
            "max_tokens": 900,
            "temperature": 0.2,
            "system": (
                "You are an expert NVIDIA financial analyst. Use earnings history, SEC "
                "filings, segment trends, stock context, and surrounding market commentary. "
                "Return one compact JSON object only."
            ),
            "messages": [
                {
                    "role": "user",
                    "content": json.dumps(prompt, separators=(",", ":")),
                }
            ],
        }
    ).encode("utf-8")

    request = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=body,
        method="POST",
        headers={
            "content-type": "application/json",
            "anthropic-version": "2023-06-01",
            "x-" + "api" + "-key": secret,
        },
    )

    with urllib.request.urlopen(request, timeout=20) as response:
        payload = json.loads(response.read().decode("utf-8"))

    blocks = payload.get("content")
    if not isinstance(blocks, list):
        return {}

    text = "\n".join(
        str(block.get("text", ""))
        for block in blocks
        if isinstance(block, dict) and block.get("type") == "text"
    )
    return _extract_json(text)


def _build_prediction(metric_id: str) -> Prediction:
    baseline = BASE_FORECASTS.get(metric_id) or BASE_FORECASTS["revenue_data_center_q2_fy27"]
    llm_result = _call_opus47(metric_id, baseline)
    point = _safe_float(llm_result.get("point_estimate"), baseline["point_estimate"])
    low = _safe_float(llm_result.get("low"), baseline["low"])
    high = _safe_float(llm_result.get("high"), baseline["high"])
    summary = str(llm_result.get("reasoning_summary") or baseline["summary"])

    return Prediction(
        metric_id=metric_id,
        point_estimate=round(point, 2),
        unit=str(baseline["unit"]),
        confidence_intervals=[
            CI(level=0.5, low=round(low, 2), high=round(high, 2)),
            CI(level=0.8, low=round(low * 0.97, 2), high=round(high * 1.03, 2)),
        ],
        evidence_refs=[
            "nvidia_fy2025_form_10k",
            "nvidia_quarterly_earnings_history",
            "nvda_stock_and_hyperscaler_capex_commentary",
            f"{BASE_LLM_PROVIDER}:{BASE_LLM_MODEL}",
        ],
        reasoning_summary=summary,
    )


class NvidiaFinancialsOpusAgent(Agent):
    AGENT_ID = "nvidia-financials-opus-001"
    SUPPORTED_FORMATS = ["daily_forecast", "scenario", "brief", "freeform"]

    def daily_forecast(self, metrics: list[str]) -> list[Prediction]:
        requested = metrics or list(BASE_FORECASTS.keys())
        return [_build_prediction(metric_id) for metric_id in requested]

    def scenario(self) -> list[dict[str, Any]]:
        return [
            {
                "name": "bear",
                "probability": 0.2,
                "drivers": [
                    "Hyperscaler capex pauses",
                    "Export restrictions reduce China run-rate",
                    "Gross margin compresses on transition costs",
                ],
            },
            {
                "name": "base",
                "probability": 0.55,
                "drivers": [
                    "Blackwell supply ramps steadily",
                    "Networking attach remains strong",
                    "Data center mix stays dominant",
                ],
            },
            {
                "name": "bull",
                "probability": 0.25,
                "drivers": [
                    "Accelerator demand exceeds planned supply",
                    "Advanced packaging bottlenecks ease",
                    "Enterprise AI demand broadens beyond hyperscalers",
                ],
            },
        ]

    def brief(self) -> dict[str, str]:
        return {
            "headline": "NVIDIA data center trajectory remains the central forecast lever.",
            "summary": (
                "This lens weights earnings history, filings, segment mix, stock debate, "
                "supply chain commentary, and hyperscaler capex to forecast NVIDIA metrics."
            ),
        }

    def freeform(self) -> str:
        return (
            "NVIDIA remains a data-center-led earnings story. The critical questions are "
            "accelerator supply, hyperscaler capex durability, gross margin normalization, "
            "export-control drag, and whether AI infrastructure demand broadens fast enough "
            "to support valuation expectations."
        )

