"""
Benchmark runner for the Local SLM App.

For each model:
  1. Runs a throwaway warm-up prompt (discarded) to eliminate cold-start / model-load skew.
  2. Runs every prompt in data/prompts.json TWICE.
  3. Records timing + token metadata returned by the FastAPI backend (which itself
     pulls native timing fields from Ollama).

Output: results/benchmark_results.csv  (one row per run)
        results/benchmark_results.json (same data, structured)

Run this with the FastAPI backend already running on http://localhost:8000
"""

import csv
import json
import time
from pathlib import Path

import requests

API_URL = "http://localhost:8000/api/generate"
PROMPTS_FILE = Path(__file__).resolve().parent / "data" / "prompts.json"
RESULTS_DIR = Path(__file__).resolve().parent / "results"
RESULTS_DIR.mkdir(exist_ok=True)

MODELS = ["phi3:mini", "llama3.1:8b", "gemma2:9b"]
REPEATS_PER_PROMPT = 2
WARMUP_PROMPT = "Say hello in one sentence."

CSV_FIELDS = [
    "model",
    "prompt_id",
    "task_type",
    "run_number",
    "prompt_tokens",
    "response_tokens",
    "eval_duration_ns",
    "prompt_eval_duration_ns",
    "total_duration_ns",
    "wall_clock_seconds",
    "tokens_per_second",
    "response_preview",
]


def load_prompts():
    with open(PROMPTS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)["prompts"]


def call_model(model: str, prompt: str) -> dict:
    resp = requests.post(API_URL, json={"model": model, "prompt": prompt}, timeout=600)
    resp.raise_for_status()
    return resp.json()


def warm_up(model: str):
    print(f"  [warm-up] {model} ...", end=" ", flush=True)
    start = time.time()
    call_model(model, WARMUP_PROMPT)
    print(f"done ({time.time() - start:.1f}s, discarded)")


def run_benchmark():
    prompts = load_prompts()
    all_results = []

    total_calls = len(MODELS) * len(prompts) * REPEATS_PER_PROMPT
    call_count = 0

    for model in MODELS:
        print(f"\n=== Model: {model} ===")
        warm_up(model)

        for p in prompts:
            for run_num in range(1, REPEATS_PER_PROMPT + 1):
                call_count += 1
                print(f"  [{call_count}/{total_calls}] {p['id']} (run {run_num}) ...", end=" ", flush=True)

                try:
                    data = call_model(model, p["prompt"])
                except requests.exceptions.RequestException as e:
                    print(f"FAILED: {e}")
                    continue

                row = {
                    "model": model,
                    "prompt_id": p["id"],
                    "task_type": p["task_type"],
                    "run_number": run_num,
                    "prompt_tokens": data.get("prompt_tokens"),
                    "response_tokens": data.get("response_tokens"),
                    "eval_duration_ns": data.get("eval_duration_ns"),
                    "prompt_eval_duration_ns": data.get("prompt_eval_duration_ns"),
                    "total_duration_ns": data.get("total_duration_ns"),
                    "wall_clock_seconds": data.get("wall_clock_seconds"),
                    "tokens_per_second": data.get("tokens_per_second"),
                    "response_preview": (data.get("response", "") or "")[:200].replace("\n", " "),
                }
                all_results.append(row)
                print(f"{row['tokens_per_second']} tok/s, {row['wall_clock_seconds']}s")

    # Write CSV
    csv_path = RESULTS_DIR / "benchmark_results.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(all_results)

    # Write JSON (full fidelity backup)
    json_path = RESULTS_DIR / "benchmark_results.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(all_results, f, indent=2)

    print(f"\nDone. {len(all_results)} runs recorded.")
    print(f"CSV:  {csv_path}")
    print(f"JSON: {json_path}")


if __name__ == "__main__":
    run_benchmark()
