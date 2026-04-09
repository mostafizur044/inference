from functools import lru_cache

from .config import get_vllm_model
from .errors import InferenceConfigError


@lru_cache(maxsize=1)
def _engine():
    try:
        from vllm import LLM  # pyright: ignore[reportMissingImports]
    except Exception as exc:
        raise InferenceConfigError(
            "vLLM backend selected, but 'vllm' is not installed."
        ) from exc

    return LLM(model=get_vllm_model())


def generate_text(prompt: str, max_tokens: int) -> str:
    try:
        from vllm import SamplingParams  # pyright: ignore[reportMissingImports]
    except Exception as exc:
        raise InferenceConfigError(
            "vLLM backend selected, but 'vllm' could not provide SamplingParams."
        ) from exc

    result = _engine().generate([prompt], SamplingParams(max_tokens=max_tokens))
    return result[0].outputs[0].text


def generate_batch(prompts: list[str], max_tokens: list[int]) -> list[str]:
    return [generate_text(prompt, token_limit) for prompt, token_limit in zip(prompts, max_tokens)]
