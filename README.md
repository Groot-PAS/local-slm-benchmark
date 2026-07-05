# Local SLM App — Offline Inference Benchmark with Ollama

A locally-hosted AI app running small language models (SLMs) entirely offline via [Ollama](https://ollama.com), with a full benchmarking pipeline comparing 3 models on the same consumer hardware across speed, latency, and output quality.

This project exists to answer a practical question: **if you can't (or don't want to) call a cloud LLM API — for privacy, cost, or latency reasons — what do you actually get by running smaller models locally, and what do you give up?**

---

## Table of Contents
- [Interface](#interface)
- [Architecture](#architecture)
- [Hardware Baseline](#hardware-baseline)
- [Setup & Reproduction](#setup--reproduction)
- [Benchmark Methodology](#benchmark-methodology)
- [Results](#results)
- [Quality vs Speed Tradeoff Analysis](#quality-vs-speed-tradeoff-analysis)
- [Privacy, Latency & Cost Constraints](#privacy-latency--cost-constraints)
- [Limitations](#limitations)
- [Project Structure](#project-structure)

---

## Interface

![App interface](results/screenshot_ui.png)

The frontend is a single-file HTML/CSS/JS console styled around the project's actual subject matter — comparing local models under real hardware constraints — rather than a generic chat UI:

- A top **signal panel** shows a small mascot glyph per model plus a pulsing "LOCAL · OFFLINE · NO CLOUD" badge, reinforcing the core premise of the project at a glance.
- **Model cards** display real numbers pulled from this project's own benchmark results (tokens/sec and quality score) instead of placeholder copy, so the choice between models is grounded in the data above, not marketing language.
- Each model has a distinct glyph reflecting its measured behavior — a jagged, fast-but-unstable mark for `phi3:mini`, a balanced form for `llama3.1:8b`, a deliberate shield-like form for `gemma2:9b`.
- The output panel streams responses with a live **telemetry strip** (total time, time to first token, estimated tokens/sec) so the speed/quality tradeoff is visible during actual use, not just in the offline charts.

*(Save a screenshot of the running app to `results/screenshot_ui.png` for this image to render.)*

---

## Architecture

```
Browser (index.html)
      │  HTTP (streaming)
      ▼
FastAPI backend (app/main.py)
      │  REST API
      ▼
Ollama (localhost:11434)
      │
      ▼
Local model weights on disk (phi3:mini, llama3.1:8b, gemma2:9b)
```

The FastAPI backend is a thin proxy over Ollama's native REST API. It adds:
- A fixed allow-list of 3 models (prevents arbitrary model calls)
- Structured request logging (`logs/requests.jsonl`) — every single request, streamed or not, is logged with full timing metadata pulled directly from Ollama's response (prompt tokens, response tokens, eval duration, total duration)
- Both a streaming endpoint (for the live UI) and a non-streaming endpoint (used by the benchmark script, since it's simpler to parse programmatically)

No request ever leaves the machine. Ollama, the backend, and the frontend all run on `localhost`.

---

## Hardware Baseline

All benchmarks in this report were run on a single machine — these numbers are **not universal** and will vary significantly on different hardware, especially GPUs with more VRAM.

| Component | Spec |
|---|---|
| Device | Windows laptop |
| CPU | AMD Ryzen 7 6800H (8 cores / 16 threads) |
| GPU | NVIDIA RTX 3050 Laptop, 4GB VRAM |
| RAM | 16GB |
| OS | Windows 11, PowerShell |
| Ollama version | (see `hardware.md`) |

**Why this matters**: the 4GB VRAM ceiling means only the smallest model (`phi3:mini`, ~2.2GB) fits fully in VRAM. `llama3.1:8b` (~4.7GB) and `gemma2:9b` (~5.5GB) both partially spill into system RAM/CPU, which directly explains why the speed gap between models is as large as it is in these results. On a machine with more VRAM (e.g. a desktop RTX 4080 with 16GB), the gap between `llama3.1:8b` and `gemma2:9b` would likely shrink substantially.

---

## Setup & Reproduction

### 1. Prerequisites
- [Ollama](https://ollama.com) installed
- Python 3.10+
- ~10GB free disk space for model weights

### 2. Install and pull models
```powershell
ollama pull phi3:mini
ollama pull llama3.1:8b
ollama pull gemma2:9b
```

### 3. Set up the Python environment
```powershell
python -m venv venv
venv\Scripts\activate
pip install fastapi uvicorn requests pydantic pandas matplotlib
```

### 4. Run the backend
```powershell
uvicorn app.main:app --reload --port 8000
```

### 5. Use the app
Open `app/static/index.html` in a browser. Pick a model, enter a prompt, click Generate.

### 6. Reproduce the benchmark
```powershell
python benchmark.py                    # runs all 15 prompts x 3 models x 2 repeats -> results/benchmark_results.csv
python analyze_summary.py              # aggregate speed/latency stats
python build_scoring_worksheet.py      # generates a worksheet for manual quality scoring
# ... fill in results/quality_scores_template.csv by hand ...
python build_charts.py                 # merges speed + quality, generates final charts
```

---

## Benchmark Methodology

- **15 fixed prompts** spanning 5 task types (3 prompts each): factual Q&A, summarization, reasoning/math, C++ code generation, creative writing.
- Each prompt run **twice per model** (90 total runs) to account for run-to-run variance.
- A **throwaway warm-up prompt** is run and discarded before timing begins, per model, to avoid skewing results with one-time model-load overhead (cold start can add 5-10s that has nothing to do with actual inference speed).
- **Speed metrics** (tokens/sec, wall-clock time, prompt/response token counts) are captured automatically from Ollama's native timing fields, logged for every run.
- **Quality metrics** (correctness, coherence, task completion — each 1-5) were scored manually by comparing all 3 models' responses to the same prompt side-by-side, using only the first repeat per prompt (15 comparisons, 45 total scores) to keep scoring consistent and manageable.

---

## Results

### Inference Speed

![Tokens per second by model](results/chart_tokens_per_second.png)

### Latency Distribution

![Latency distribution by model](results/chart_latency_boxplot.png)

### Quality vs Speed

![Quality vs speed tradeoff](results/chart_quality_vs_speed.png)

### Final Summary Table

| Model | Avg Tokens/sec | Avg Wall-Clock (s) | Correctness | Coherence | Task Completion | Overall Quality |
|---|---|---|---|---|---|---|
| phi3:mini | 26.82 | 28.77 | 2.93 | 2.33 | 2.67 | 2.64 |
| llama3.1:8b | 11.51 | 25.88 | 4.80 | 4.93 | 4.73 | 4.82 |
| gemma2:9b | 8.18 | 37.68 | 5.00 | 5.00 | 5.00 | 5.00 |

---

## Quality vs Speed Tradeoff Analysis

**1. The tradeoff is a cliff, not a gradient.** The scatter plot shows two clusters, not a smooth line: `llama3.1:8b` and `gemma2:9b` sit close together at high quality, while `phi3:mini` sits alone at high speed but low quality. There is no model here offering "medium speed, medium quality" — on this specific 3-model lineup, you either get reliable output or fast output, not something proportionally in between.

**2. Raw tokens/sec is not the same as felt speed.** `phi3:mini` generates tokens 2.3x faster than `llama3.1:8b` (26.82 vs 11.51 tok/s), but its *average wall-clock response time* is actually slightly *worse* (28.77s vs 25.88s). This is because `phi3:mini` tends to generate far more tokens per response (verbosity), sometimes rambling into unrequested follow-up content. Speed benchmarks that only report tokens/sec can be misleading if they don't also account for output length.

**3. `phi3:mini` is unreliable, not just lower quality.** Its coherence score (2.33/5) was its weakest dimension. In one directly observed case (`code_1`, palindrome function in C++), it produced a working function, then hallucinated a nonexistent "previous request" and began generating a second, unprompted code block mid-response. This is a qualitatively different failure mode than "the answer was slightly wrong" — it's a loss of task boundary, and the kind of failure that would be visibly broken in a user-facing product. The latency box plot supports this: `phi3:mini` has the widest spread and most extreme outliers (up to 138s) of all three models, consistent with occasional runaway generations.

**4. `llama3.1:8b` is the practical sweet spot on this hardware, not the largest model.** `llama3.1:8b` achieves 96% of `gemma2:9b`'s quality score (4.82 vs 5.00) while being both faster to generate tokens (11.51 vs 8.18 tok/s) and faster in real wall-clock terms (25.88s vs 37.68s) — because `gemma2:9b`'s larger footprint spills further past this machine's 4GB VRAM limit. Choosing the biggest available model is not automatically the right call once hardware constraints are factored in.

**5. Task type matters more than the headline numbers suggest.** All three models were markedly slower on code generation than on summarization or creative writing (see `results/summary_by_model_task.csv`), because code responses tend to include lengthy explanatory text alongside the code itself. A production system that only serves one task type (e.g. a summarizer) would see meaningfully different — likely better — numbers than this general-purpose benchmark shows.

---

## Privacy, Latency & Cost Constraints

### Privacy
Every prompt and response in this project was generated and processed entirely on-device — verified in Phase 1 by running inference with wifi disconnected. No prompt data is transmitted to any third party, logged externally, or usable for any provider's model training. This matters directly for use cases involving sensitive data: internal company documents, healthcare notes, legal drafts, or proprietary source code, where sending data to a cloud API may be against policy or regulation (e.g. HIPAA, GDPR, client confidentiality agreements) regardless of that provider's stated data-retention policy.

### Latency
Local inference avoids network round-trip time entirely, but is bounded by local hardware rather than provider infrastructure. On this specific hardware, wall-clock response times ranged from ~8s (fast prompts on `phi3:mini`) to ~138s (slow outliers). A typical cloud API call for a comparable model size usually returns full responses in a few seconds, backed by datacenter-grade GPUs. **Local inference is not automatically faster** — it trades network latency for hardware-constrained compute latency, and on modest consumer hardware (4GB VRAM here), that trade can go against you for larger models.

### Cost
There is no per-token billing for local inference — the cost is entirely upfront (hardware) and ongoing (electricity), rather than usage-based. Rough back-of-envelope comparison:
- **Cloud API cost avoided**: at typical published rates for comparable 7-9B parameter models (~$0.10-0.20 per million tokens), this benchmark's ~90 requests (~25,000 total response tokens observed) would have cost well under $0.01 in a cloud API — for low-volume, occasional use, cloud APIs are often cheaper in absolute terms than justifying dedicated local hardware.
- **Where local wins**: at high request volume (e.g. thousands of requests/day, sustained), local inference cost stays flat (hardware you already own + electricity) while cloud API cost scales linearly. The breakeven point depends heavily on request volume and hardware already owned — for someone who already owns a capable GPU laptop for other reasons, the marginal cost of local inference is close to zero.

---

## Limitations

- **Single hardware configuration**: all results are specific to this machine (16GB RAM, RTX 3050 4GB VRAM). Results will differ substantially on hardware with more VRAM or a different CPU/GPU balance.
- **Small test set**: 15 prompts is enough to reveal a directional pattern, not a statistically rigorous benchmark. A production evaluation would use hundreds of prompts per task type.
- **Manual quality scoring introduces subjectivity**: scores were assigned by one person reading responses side-by-side, not by a formal, calibrated rubric with multiple reviewers. Scores should be read as directionally meaningful, not as precise measurements.
- **Only 3 models tested, at one quantization level (whatever Ollama defaults to for each)**: different quantization levels (e.g. Q4 vs Q8) would shift both the speed and quality numbers for the same base model.
- **General-purpose prompt set**: a narrower, single-task deployment (e.g. only summarization) would likely show different, probably better, numbers for all three models than this broad benchmark.

---

## Project Structure

```
local-slm-app/
├── app/
│   ├── main.py                  # FastAPI backend
│   └── static/
│       └── index.html           # Frontend UI
├── data/
│   └── prompts.json             # Fixed 15-prompt benchmark set
├── logs/
│   └── requests.jsonl           # Every request ever made, with full timing metadata
├── results/
│   ├── benchmark_results.csv    # Raw speed/latency data, 90 rows
│   ├── benchmark_results.json   # Same data, JSON format
│   ├── summary_by_model.csv     # Aggregated speed stats per model
│   ├── summary_by_model_task.csv# Aggregated speed stats per model x task type
│   ├── scoring_worksheet.md     # Human-readable side-by-side responses for scoring
│   ├── quality_scores_template.csv # Manual quality scores (filled in)
│   ├── final_summary.csv        # Combined speed + quality summary
│   ├── chart_tokens_per_second.png
│   ├── chart_latency_boxplot.png
│   └── chart_quality_vs_speed.png
├── benchmark.py                 # Automated benchmark runner
├── analyze_summary.py           # Speed/latency aggregation
├── build_scoring_worksheet.py   # Generates manual scoring worksheet
├── build_charts.py              # Merges data, generates final charts
├── hardware.md                  # Hardware baseline record
└── README.md                    # This file
```
