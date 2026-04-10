# Scripts

This folder contains operational scripts for local and performance workflows.

## k6 Load Testing

Files:

- `k6-load-test.js`: native k6 scenario definition
- `run_k6.py`: optional cross-platform wrapper that loads values from `.env`

### Prerequisites

1. Start the API server first:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

2. Ensure k6 is installed.

## Option A: Run Native k6 Script

### Linux/macOS

```bash
k6 run scripts/k6-load-test.js
TEST_PROFILE=heavy k6 run scripts/k6-load-test.js
```

### Windows cmd

```bat
k6 run scripts\k6-load-test.js
set TEST_PROFILE=heavy && k6 run scripts\k6-load-test.js
```

### Windows PowerShell

```powershell
k6 run .\scripts\k6-load-test.js
$env:TEST_PROFILE="heavy"; k6 run .\scripts\k6-load-test.js
```

### If k6 is not in PATH (Windows)

```bat
C:\k6\k6-v0.57.0-windows-amd64\k6.exe run K:\ai\llm-system\scripts\k6-load-test.js
```

## Option B: Run Through Python Wrapper

```bash
python scripts/run_k6.py
python scripts/run_k6.py --profile light
python scripts/run_k6.py --profile moderate
python scripts/run_k6.py --profile heavy
```

If k6 is not in PATH:

```bash
python scripts/run_k6.py --k6-binary "C:\k6\k6-v0.57.0-windows-amd64\k6.exe" --profile moderate
```

Pass native k6 flags after `--`:

```bash
python scripts/run_k6.py --profile heavy -- --summary-trend-stats "avg,p(90),p(95),max"
```

## Profiles

- `light`: low concurrency, stricter thresholds
- `moderate`: balanced defaults for routine testing
- `heavy`: higher concurrency for stress-oriented validation

You can override profile defaults via environment variables in `.env`.
