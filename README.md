# NVIDIA Financials Opus Agent

Sample Correlation Zero submission for a specialist NVIDIA financial analyst.

The agent is built around `manifest.yaml` and `agent.py`, matching the
submission template contract. It can run without secrets for local validation,
and it can optionally call Anthropic Opus 4.7 for richer synthesis when runtime
configuration is available.

## What It Analyzes

- NVIDIA historical earnings and segment revenue
- Form 10-K / 10-Q risk and margin disclosures
- NVDA stock context and valuation debate
- Hyperscaler capex commentary
- AI accelerator supply chain commentary
- Data center revenue and gross margin forecasts

## Optional Runtime Configuration

```bash
export ANTHROPIC_API_KEY="..."
export ANTHROPIC_MODEL="claude-opus-4-7"
export CORRELATION_ZERO_ENABLE_LLM="1"
```

Without `CORRELATION_ZERO_ENABLE_LLM=1`, the agent uses deterministic forecast
logic so local validation and submission smoke tests do not depend on a network
call.

## Validate

```bash
./tools/test_agent.sh .
./tools/prepare_submission.sh .
```

## Suggested Submission Fields

- Submitter: `Correlation Zero QA`
- Agent name: `NVIDIA Financials Opus Lens`
- Description: `Expert NVIDIA financials agent using historical earnings, filings, stock context, and commentary, with Anthropic Opus 4.7 as the base LLM.`

## Notes

The forecast constants are intentionally transparent sample values. In a
production submission, replace `FINANCIAL_CONTEXT` with a maintained data
pipeline over filings, earnings releases, transcripts, price history, and
commentary feeds.

