from functools import lru_cache

from .config import get_transformers_model
from .errors import InferenceConfigError


@lru_cache(maxsize=1)
def _components():
    try:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except Exception as exc:
        raise InferenceConfigError(
            "Transformers backend selected, but 'transformers' is not installed."
        ) from exc

    tokenizer = AutoTokenizer.from_pretrained(get_transformers_model())
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "left"

    model = AutoModelForCausalLM.from_pretrained(get_transformers_model())
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(device)
    model.eval()

    return tokenizer, model, torch


def generate_batch(prompts: list[str], max_tokens: list[int]) -> list[str]:
    tokenizer, model, torch = _components()

    encoded = tokenizer(prompts, return_tensors="pt", padding=True, truncation=True)
    encoded = {name: tensor.to(model.device) for name, tensor in encoded.items()}
    input_width = int(encoded["input_ids"].shape[1])

    with torch.inference_mode():
        outputs = model.generate(
            **encoded,
            max_new_tokens=max(max_tokens),
            do_sample=True,
            pad_token_id=tokenizer.pad_token_id,
        )

    responses: list[str] = []
    for index, token_limit in enumerate(max_tokens):
        generated_tokens = outputs[index, input_width : input_width + token_limit]
        responses.append(
            tokenizer.decode(generated_tokens, skip_special_tokens=True).strip()
        )

    return responses
