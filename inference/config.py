import os

from dotenv import load_dotenv

load_dotenv(override=False)


def _clean_env_value(value: str) -> str:
    # Be tolerant of copied values like: "128  # queue cap"
    return value.split("#", 1)[0].strip()


def _get_int(name: str, default: str, minimum: int) -> int:
    raw = os.getenv(name, default)
    return max(minimum, int(_clean_env_value(raw)))


def _get_float(name: str, default: str, minimum: float) -> float:
    raw = os.getenv(name, default)
    return max(minimum, float(_clean_env_value(raw)))


def get_backend_name() -> str:
    value = os.getenv("LLM_BACKEND", "transformers")
    return value.strip().lower().replace("-", "_")


def get_transformers_model() -> str:
    return os.getenv("TRANSFORMERS_MODEL", "distilgpt2")


def get_batch_size() -> int:
    return _get_int("INFERENCE_BATCH_SIZE", "8", 1)


def get_batch_wait_ms() -> int:
    return _get_int("INFERENCE_BATCH_WAIT_MS", "25", 1)


def get_max_queue_size() -> int:
    return _get_int("INFERENCE_MAX_QUEUE_SIZE", "128", 1)


def get_request_timeout_seconds() -> float:
    return _get_float("INFERENCE_REQUEST_TIMEOUT_SECONDS", "120", 0.1)


def get_logging_interval_seconds() -> float:
    return _get_float("INFERENCE_LOG_INTERVAL_SECONDS", "10", 1.0)


def get_vllm_model() -> str:
    return os.getenv("VLLM_MODEL", "Qwen/Qwen2.5-1.5B-Instruct")
