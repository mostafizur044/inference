# LLM Inference Server (Queued and Batched)

This repository is a learning-first LLM inference service designed to evolve into a production-grade system over time.

It exposes a small HTTP API with an async request queue and micro-batching worker. The current implementation prioritizes clean architecture and practical runtime controls over feature breadth.

## Why This Project Exists

This project helps you learn and iterate on core inference-server concepts:

- asynchronous request handling
- queue-based backpressure
- micro-batch construction
- timeout and error handling
- performance and resource metrics
- load testing with repeatable scenarios

## Current Features

- FastAPI-based API server
- Background queue and worker model
- Configurable micro-batch size and batch wait window
- Queue capacity control (429 under pressure)
- Request-level timeout handling
- Basic metrics endpoint with latency percentiles and process usage
- k6 load test script for throughput and latency validation
- Backend abstraction supporting:
  - transformers (implemented)
  - vLLM (adapter path included)

## Architecture Summary

High-level request flow:

1. Client sends `POST /generate`.
2. API handler enqueues request into `InferenceService`.
3. Worker collects requests for a short batch window.
4. Worker executes one backend batch call.
5. Results are mapped back to original requests in-order.
6. API returns each response to the correct caller.

Why queue + batching:

- improves throughput under concurrent load
- provides controlled backpressure when capacity is reached
- offers a tunable latency/throughput trade-off

## Quick Start

### 1) Install dependencies

```bash
pip install -r requirements.txt
```

### 2) Configure environment

Copy `.env.example` to `.env` and adjust values as needed.

```bash
cp .env.example .env
```

On Windows PowerShell, you can also set runtime values directly:

```powershell
$env:LLM_BACKEND="transformers"
$env:TRANSFORMERS_MODEL="distilgpt2"
$env:INFERENCE_BATCH_SIZE="8"
$env:INFERENCE_BATCH_WAIT_MS="25"
$env:INFERENCE_MAX_QUEUE_SIZE="128"
$env:INFERENCE_REQUEST_TIMEOUT_SECONDS="120"
$env:INFERENCE_LOG_INTERVAL_SECONDS="10"
```

### 3) Run the server

```bash
uvicorn app.main:app --reload
```

### 4) Smoke test

```bash
curl -X POST http://localhost:8000/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "What is machine learning?", "max_tokens": 64}'
```

## Configuration Reference

All configuration is environment-based and `.env` is supported.

| Variable | Default | Description |
|---|---|---|
| `LLM_BACKEND` | `transformers` | Backend selector (`transformers`, `vllm`) |
| `TRANSFORMERS_MODEL` | `distilgpt2` | Hugging Face model id for transformers backend |
| `VLLM_MODEL` | `Qwen/Qwen2.5-1.5B-Instruct` | Model id for vLLM backend |
| `INFERENCE_BATCH_SIZE` | `8` | Max requests per micro-batch |
| `INFERENCE_BATCH_WAIT_MS` | `25` | Batch collection wait window in ms |
| `INFERENCE_MAX_QUEUE_SIZE` | `128` | Queue capacity before returning 429 |
| `INFERENCE_REQUEST_TIMEOUT_SECONDS` | `120` | End-to-end request timeout |
| `INFERENCE_LOG_INTERVAL_SECONDS` | `10` | Periodic service log interval |
| `HF_HUB_DISABLE_SYMLINKS_WARNING` | `1` (recommended on Windows) | Suppress symlink warning when needed |

Note: On Windows without Developer Mode, Hugging Face cache may warn about symlink limitations. Caching still works.

## API

### POST /generate

Generate text from a prompt.

Request body:

```json
{
  "prompt": "Explain batching in simple terms.",
  "max_tokens": 64,
  "timeout_seconds": 120
}
```

Response body:

```json
{
  "response": "...generated text...",
  "backend": "transformers"
}
```

### GET /health

Service health and queue state.

### GET /metrics

Basic performance/resource metrics including:

- request totals and rate
- latency percentiles (`p50`, `p80`, `p90`, `p95`, `p99`)
- queue depth/capacity
- process CPU, memory, and thread usage

## Load Testing

The repository includes an integrated k6 script:

- `scripts/k6-load-test.js`

Run:

```bash
k6 run scripts/k6-load-test.js
```

Override scenario values via env variables, for example:

```bash
BASE_URL=http://localhost:8000 \
MAX_TOKENS=128 \
TIMEOUT_SECONDS=30 \
STAGE_1_TARGET=5 \
STAGE_2_TARGET=20 \
STAGE_3_TARGET=40 \
STAGE_4_TARGET=60 \
STAGE_5_TARGET=0 \
k6 run scripts/k6-load-test.js
```

## Bruno API Collection

A Bruno collection is available under:

- `bruno_collection/inference/health.bru`
- `bruno_collection/inference/metrics.bru`
- `bruno_collection/inference/generate-post.bru`

## Project Structure

- `app/` FastAPI application
- `app/main.py` app creation and lifespan
- `app/routers/generate.py` API routes
- `app/schemas.py` request/response schemas
- `inference/service.py` queueing, batching, and worker orchestration
- `inference/metrics.py` basic metrics store and snapshots
- `inference/transformers_backend.py` transformers backend implementation
- `inference/vllm_backend.py` vLLM backend adapter
- `inference/config.py` environment configuration
- `inference/errors.py` custom service exceptions
- `scripts/k6-load-test.js` integrated load test scenario


## License

Add a license before publishing publicly (for example, MIT or Apache-2.0).
