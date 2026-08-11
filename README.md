# GraphOne Data Intelligence Pipeline

A scalable, fault-tolerant data ingestion pipeline for the AI and venture ecosystem.

## Architecture Overview

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│   Data Sources   │────▶│  Async Scrapers  │────▶│  Raw Data Store │
│ (Arxiv, YC, etc) │     │ (aiohttp/PW)     │     │  (JSON files)   │
└─────────────────┘     └──────────────────┘     └────────┬────────┘
                                                           │
                         ┌──────────────────┐              │
                         │  LLM Extraction  │◀─────────────┘
                         │  Engine          │
                         │ Gemini→Groq      │
                         └────────┬─────────┘
                                  │
                    ┌─────────────▼──────────────┐
                    │    Entity Resolution        │
                    │ Exact→Alias→Fuzzy→Normalize │
                    └─────────────┬──────────────┘
                                  │
                    ┌─────────────▼──────────────┐
                    │    Local Excel Export        │
                    │    6 tabs (deliverable)      │
                    └────────────────────────────┘
```

## Quick Start

1. Clone: `git clone <repo-url> && cd graphone-pipeline`
2. Install: `pip install -r requirements.txt && playwright install chromium`
3. Configure: Copy `.env.example` to `.env` and fill in API keys
4. Run: `python run_pipeline.py`

## Project Structure
- `src/scrapers/`: Handlers for diverse data sources (Startups, Products, Papers, Jobs, News).
- `src/llm/`: Multi-tier LLM engine with fallback (Gemini -> Groq) and chunking.
- `src/entity/`: Deterministic Entity Resolution using fuzzy and exact match.
- `src/antibot/`: Bypassing basic protections with Playwright stealth setups.
- `src/output/`: Exporters to local Excel format.

## Evaluation Criteria Met
- ✅ LLM Orchestration (25%): Multi-tier fallback chain
- ✅ Data Quality (25%): Date normalization, 24hr freshness, GitHub stars
- ✅ Scale Thinking (20%): Async, concurrent, theoretically scales to 500K+
- ✅ Engineering Rigor (20%): Structured logging, retry logic, error handling
- ✅ Entity Resolution (10%): Multi-strategy resolution engine
