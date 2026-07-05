"""
Builds a manual scoring worksheet: for each of the 15 prompts, shows the
full response from all 3 models (run 1 only) side-by-side in a markdown file,
with blank score fields for you to fill in.

Run after benchmark.py has completed.
Output: results/scoring_worksheet.md   (fill this in by hand)
        results/quality_scores_template.csv  (fill scores here, used by later merge step)
"""

import csv
import json
from pathlib import Path

RESULTS_DIR = Path(__file__).resolve().parent / "results"
LOGS_PATH = Path(__file__).resolve().parent / "logs" / "requests.jsonl"
PROMPTS_PATH = Path(__file__).resolve().parent / "data" / "prompts.json"

MODELS = ["phi3:mini", "llama3.1:8b", "gemma2:9b"]


def load_full_responses_run1():
    """Return {(model, prompt_id): full_response_text} using only the FIRST occurrence per (model, prompt)."""
    with open(PROMPTS_PATH, "r", encoding="utf-8") as f:
        prompts = json.load(f)["prompts"]
    prompt_lookup = {p["prompt"]: p["id"] for p in prompts}
    prompt_text_by_id = {p["id"]: p["prompt"] for p in prompts}
    task_type_by_id = {p["id"]: p["task_type"] for p in prompts}

    responses = {}
    seen = set()

    with open(LOGS_PATH, "r", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            model = rec.get("model")
            prompt_text = rec.get("prompt")
            prompt_id = prompt_lookup.get(prompt_text)
            if prompt_id is None:
                continue

            key = (model, prompt_id)
            if key in seen:
                continue  # only keep the first (run 1)
            seen.add(key)
            responses[key] = rec.get("response", "")

    return responses, prompt_text_by_id, task_type_by_id


def main():
    responses, prompt_text_by_id, task_type_by_id = load_full_responses_run1()
    prompt_ids = sorted(task_type_by_id.keys())

    md_lines = [
        "# Quality Scoring Worksheet",
        "",
        "For each prompt below, read all 3 model responses and score each on 1-5 for:",
        "- **Correctness**: is the content factually/logically right?",
        "- **Coherence**: is it clear, well-structured, not repetitive or rambling?",
        "- **Task Completion**: did it fully do what was asked, in the right format?",
        "",
        "Fill your scores into `quality_scores_template.csv` (same prompt_id/model rows), not this file.",
        "This file is just for reading the responses side-by-side.",
        "",
        "---",
        "",
    ]

    csv_rows = []

    for pid in prompt_ids:
        task_type = task_type_by_id[pid]
        prompt_text = prompt_text_by_id[pid]

        md_lines.append(f"## {pid}  ({task_type})")
        md_lines.append(f"**Prompt:** {prompt_text}")
        md_lines.append("")

        for model in MODELS:
            response = responses.get((model, pid), "[MISSING]")
            md_lines.append(f"### {model}")
            md_lines.append("```")
            md_lines.append(response)
            md_lines.append("```")
            md_lines.append("")

            csv_rows.append({
                "prompt_id": pid,
                "task_type": task_type,
                "model": model,
                "correctness": "",
                "coherence": "",
                "task_completion": "",
            })

        md_lines.append("---")
        md_lines.append("")

    md_path = RESULTS_DIR / "scoring_worksheet.md"
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines))

    csv_path = RESULTS_DIR / "quality_scores_template.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "prompt_id", "task_type", "model", "correctness", "coherence", "task_completion"
        ])
        writer.writeheader()
        writer.writerows(csv_rows)

    print(f"Worksheet (read this):        {md_path}")
    print(f"Score template (fill this in): {csv_path}")
    print(f"\n{len(csv_rows)} rows to score (15 prompts x 3 models, run 1 only).")


if __name__ == "__main__":
    main()
