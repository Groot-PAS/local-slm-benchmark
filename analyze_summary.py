"""
Aggregates the raw benchmark_results.csv into summary stats:
  - per-model averages (tok/s, latency, variance)
  - per-model x per-task-type averages

Run after benchmark.py has completed. Outputs:
  results/summary_by_model.csv
  results/summary_by_model_task.csv
"""

import pandas as pd
from pathlib import Path

RESULTS_DIR = Path(__file__).resolve().parent / "results"
RAW_CSV = RESULTS_DIR / "benchmark_results.csv"


def main():
    df = pd.read_csv(RAW_CSV)

    # Convert ns -> seconds for readability
    df["eval_duration_s"] = df["eval_duration_ns"] / 1e9
    df["total_duration_s"] = df["total_duration_ns"] / 1e9

    # --- Summary 1: per model overall ---
    by_model = df.groupby("model").agg(
        avg_tokens_per_second=("tokens_per_second", "mean"),
        std_tokens_per_second=("tokens_per_second", "std"),
        avg_wall_clock_seconds=("wall_clock_seconds", "mean"),
        std_wall_clock_seconds=("wall_clock_seconds", "std"),
        avg_response_tokens=("response_tokens", "mean"),
        min_tokens_per_second=("tokens_per_second", "min"),
        max_tokens_per_second=("tokens_per_second", "max"),
        n_runs=("tokens_per_second", "count"),
    ).round(2)

    print("\n=== Per-Model Summary ===")
    print(by_model.to_string())
    by_model.to_csv(RESULTS_DIR / "summary_by_model.csv")

    # --- Summary 2: per model x task type ---
    by_model_task = df.groupby(["model", "task_type"]).agg(
        avg_tokens_per_second=("tokens_per_second", "mean"),
        avg_wall_clock_seconds=("wall_clock_seconds", "mean"),
        n_runs=("tokens_per_second", "count"),
    ).round(2)

    print("\n=== Per-Model x Task-Type Summary ===")
    print(by_model_task.to_string())
    by_model_task.to_csv(RESULTS_DIR / "summary_by_model_task.csv")

    print(f"\nWritten:\n  {RESULTS_DIR / 'summary_by_model.csv'}\n  {RESULTS_DIR / 'summary_by_model_task.csv'}")


if __name__ == "__main__":
    main()
