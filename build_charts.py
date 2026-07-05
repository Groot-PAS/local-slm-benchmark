"""
Final analysis: merges benchmark_results.csv (speed) with quality_scores_template.csv
(your manual scores) and produces 3 charts:
  1. Average tokens/sec by model (bar chart)
  2. Wall-clock latency distribution by model (box plot)
  3. Quality vs Speed (scatter plot) -- the centerpiece chart

Run after you've filled in quality_scores_template.csv.
Outputs (all in results/):
  chart_tokens_per_second.png
  chart_latency_boxplot.png
  chart_quality_vs_speed.png
  final_summary.csv
"""

import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

RESULTS_DIR = Path(__file__).resolve().parent / "results"
SPEED_CSV = RESULTS_DIR / "benchmark_results.csv"
QUALITY_CSV = RESULTS_DIR / "quality_scores_template.csv"

MODEL_ORDER = ["phi3:mini", "llama3.1:8b", "gemma2:9b"]
COLORS = {"phi3:mini": "#4C72B0", "llama3.1:8b": "#DD8452", "gemma2:9b": "#55A868"}


def main():
    speed_df = pd.read_csv(SPEED_CSV)
    quality_df = pd.read_csv(QUALITY_CSV)

    # Ensure quality scores are numeric (blank cells would otherwise be strings/NaN)
    for col in ["correctness", "coherence", "task_completion"]:
        quality_df[col] = pd.to_numeric(quality_df[col], errors="coerce")

    missing = quality_df[quality_df[["correctness", "coherence", "task_completion"]].isna().any(axis=1)]
    if not missing.empty:
        print(f"WARNING: {len(missing)} rows in quality_scores_template.csv have missing/invalid scores:")
        print(missing[["prompt_id", "model"]].to_string(index=False))
        print("These rows will be excluded from quality averages.\n")

    quality_df["quality_avg"] = quality_df[["correctness", "coherence", "task_completion"]].mean(axis=1)

    # --- Chart 1: Tokens/sec by model ---
    speed_by_model = speed_df.groupby("model")["tokens_per_second"].mean().reindex(MODEL_ORDER)

    plt.figure(figsize=(7, 5))
    bars = plt.bar(speed_by_model.index, speed_by_model.values,
                    color=[COLORS[m] for m in speed_by_model.index])
    plt.ylabel("Average Tokens / Second")
    plt.title("Inference Speed by Model")
    for bar, val in zip(bars, speed_by_model.values):
        plt.text(bar.get_x() + bar.get_width() / 2, val + 0.3, f"{val:.1f}", ha="center")
    plt.tight_layout()
    plt.savefig(RESULTS_DIR / "chart_tokens_per_second.png", dpi=150)
    plt.close()
    print("Saved chart_tokens_per_second.png")

    # --- Chart 2: Latency distribution (box plot) ---
    plt.figure(figsize=(7, 5))
    data_by_model = [speed_df[speed_df["model"] == m]["wall_clock_seconds"].values for m in MODEL_ORDER]
    bp = plt.boxplot(data_by_model, labels=MODEL_ORDER, patch_artist=True)
    for patch, model in zip(bp["boxes"], MODEL_ORDER):
        patch.set_facecolor(COLORS[model])
    plt.ylabel("Wall-Clock Response Time (seconds)")
    plt.title("Latency Distribution by Model")
    plt.tight_layout()
    plt.savefig(RESULTS_DIR / "chart_latency_boxplot.png", dpi=150)
    plt.close()
    print("Saved chart_latency_boxplot.png")

    # --- Chart 3: Quality vs Speed scatter (the centerpiece) ---
    quality_by_model = quality_df.groupby("model")["quality_avg"].mean().reindex(MODEL_ORDER)

    plt.figure(figsize=(7, 6))
    for model in MODEL_ORDER:
        plt.scatter(speed_by_model[model], quality_by_model[model],
                    s=200, color=COLORS[model], label=model, edgecolors="black", zorder=3)
        plt.annotate(model,
                     (speed_by_model[model], quality_by_model[model]),
                     textcoords="offset points", xytext=(10, 5))
    plt.xlabel("Average Tokens / Second (higher = faster)")
    plt.ylabel("Average Quality Score, 1-5 (higher = better)")
    plt.title("Quality vs Speed Tradeoff")
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(RESULTS_DIR / "chart_quality_vs_speed.png", dpi=150)
    plt.close()
    print("Saved chart_quality_vs_speed.png")

    # --- Final combined summary table ---
    final = pd.DataFrame({
        "model": MODEL_ORDER,
        "avg_tokens_per_second": speed_by_model.values,
        "avg_wall_clock_seconds": speed_df.groupby("model")["wall_clock_seconds"].mean().reindex(MODEL_ORDER).values,
        "avg_correctness": quality_df.groupby("model")["correctness"].mean().reindex(MODEL_ORDER).values,
        "avg_coherence": quality_df.groupby("model")["coherence"].mean().reindex(MODEL_ORDER).values,
        "avg_task_completion": quality_df.groupby("model")["task_completion"].mean().reindex(MODEL_ORDER).values,
        "avg_quality_overall": quality_by_model.values,
    }).round(2)

    final.to_csv(RESULTS_DIR / "final_summary.csv", index=False)
    print("\n=== FINAL SUMMARY ===")
    print(final.to_string(index=False))
    print(f"\nSaved: {RESULTS_DIR / 'final_summary.csv'}")


if __name__ == "__main__":
    main()
