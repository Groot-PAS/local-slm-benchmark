"""
Local SLM App — FastAPI backend for Ollama
Handles model selection, streaming generation, and logs timing metadata
for every request so it can feed directly into the Phase 3 benchmark scripts.
"""

import json
import time
import uuid
from datetime import datetime
from pathlib import Path

import requests
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

OLLAMA_URL = "http://localhost:11434"
LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_DIR.mkdir(exist_ok=True)
LOG_FILE = LOG_DIR / "requests.jsonl"

ALLOWED_MODELS = ["phi3:mini", "llama3.1:8b", "gemma2:9b"]

app = FastAPI(title="Local SLM App")

# Allow the simple HTML/JS frontend (served from file:// or localhost) to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class GenerateRequest(BaseModel):
    model: str
    prompt: str
    system_prompt: str | None = None


def log_request(record: dict):
    """Append one JSON line per request. This file is what Phase 3 benchmarking reads."""
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


@app.get("/api/models")
def list_models():
    """Return the models available in Ollama, filtered to our approved set."""
    try:
        resp = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        resp.raise_for_status()
        installed = [m["name"] for m in resp.json().get("models", [])]
    except requests.exceptions.RequestException as e:
        raise HTTPException(status_code=503, detail=f"Ollama not reachable: {e}")

    available = [m for m in ALLOWED_MODELS if any(m in i for i in installed)]
    return {"models": available}


@app.post("/api/generate")
def generate(req: GenerateRequest):
    """
    Non-streaming endpoint. Returns the full response plus timing metadata.
    Use this one for benchmarking — cleaner to parse than the stream.
    """
    if req.model not in ALLOWED_MODELS:
        raise HTTPException(status_code=400, detail=f"Model must be one of {ALLOWED_MODELS}")

    payload = {
        "model": req.model,
        "prompt": req.prompt,
        "stream": False,
    }
    if req.system_prompt:
        payload["system"] = req.system_prompt

    request_id = str(uuid.uuid4())
    wall_start = time.time()

    try:
        resp = requests.post(f"{OLLAMA_URL}/api/generate", json=payload, timeout=300)
        resp.raise_for_status()
    except requests.exceptions.RequestException as e:
        raise HTTPException(status_code=502, detail=f"Ollama request failed: {e}")

    wall_end = time.time()
    data = resp.json()

    # Ollama returns these timing fields natively, in nanoseconds
    record = {
        "request_id": request_id,
        "timestamp": datetime.utcnow().isoformat(),
        "model": req.model,
        "prompt": req.prompt,
        "response": data.get("response", ""),
        "prompt_tokens": data.get("prompt_eval_count"),
        "response_tokens": data.get("eval_count"),
        "prompt_eval_duration_ns": data.get("prompt_eval_duration"),
        "eval_duration_ns": data.get("eval_duration"),
        "total_duration_ns": data.get("total_duration"),
        "wall_clock_seconds": round(wall_end - wall_start, 4),
    }

    # Derived metric: tokens/sec during generation (excludes prompt processing time)
    if record["response_tokens"] and record["eval_duration_ns"]:
        record["tokens_per_second"] = round(
            record["response_tokens"] / (record["eval_duration_ns"] / 1e9), 2
        )
    else:
        record["tokens_per_second"] = None

    log_request(record)
    return record


@app.post("/api/generate/stream")
def generate_stream(req: GenerateRequest):
    """
    Streaming endpoint for the UI — shows tokens as they arrive.
    Also logs timing once the stream completes.
    """
    if req.model not in ALLOWED_MODELS:
        raise HTTPException(status_code=400, detail=f"Model must be one of {ALLOWED_MODELS}")

    payload = {
        "model": req.model,
        "prompt": req.prompt,
        "stream": True,
    }
    if req.system_prompt:
        payload["system"] = req.system_prompt

    request_id = str(uuid.uuid4())
    wall_start = time.time()
    first_token_time = None

    def event_generator():
        nonlocal first_token_time
        full_response = ""
        final_meta = {}

        with requests.post(f"{OLLAMA_URL}/api/generate", json=payload, stream=True, timeout=300) as r:
            for line in r.iter_lines():
                if not line:
                    continue
                chunk = json.loads(line)

                if first_token_time is None and chunk.get("response"):
                    first_token_time = time.time()

                token = chunk.get("response", "")
                full_response += token
                yield token

                if chunk.get("done"):
                    final_meta = chunk

        wall_end = time.time()
        ttft = round(first_token_time - wall_start, 4) if first_token_time else None

        record = {
            "request_id": request_id,
            "timestamp": datetime.utcnow().isoformat(),
            "model": req.model,
            "prompt": req.prompt,
            "response": full_response,
            "prompt_tokens": final_meta.get("prompt_eval_count"),
            "response_tokens": final_meta.get("eval_count"),
            "prompt_eval_duration_ns": final_meta.get("prompt_eval_duration"),
            "eval_duration_ns": final_meta.get("eval_duration"),
            "total_duration_ns": final_meta.get("total_duration"),
            "wall_clock_seconds": round(wall_end - wall_start, 4),
            "time_to_first_token_seconds": ttft,
        }
        if record["response_tokens"] and record["eval_duration_ns"]:
            record["tokens_per_second"] = round(
                record["response_tokens"] / (record["eval_duration_ns"] / 1e9), 2
            )
        else:
            record["tokens_per_second"] = None

        log_request(record)

    return StreamingResponse(event_generator(), media_type="text/plain")


@app.get("/health")
def health():
    return {"status": "ok"}
