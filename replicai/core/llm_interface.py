"""Claude API wrapper for the reproducibility auditor pipeline."""

import json
import os
import time
from pathlib import Path

import anthropic


# Cost tracking file
COST_LOG = Path(__file__).parent.parent / "results" / "api_costs.jsonl"

# Load .env if present
_ENV_FILE = Path(__file__).parent.parent / ".env"
if _ENV_FILE.exists():
    for line in _ENV_FILE.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, val = line.partition("=")
            os.environ.setdefault(key.strip(), val.strip())


def get_client() -> anthropic.Anthropic:
    """Get an Anthropic client using the ANTHROPIC_API_KEY env var."""
    return anthropic.Anthropic()


def extract_structured(
    text: str,
    prompt: str,
    model: str = "claude-sonnet-4-20250514",
    max_tokens: int = 4096,
    temperature: float = 0.0,
) -> dict:
    """Send text to Claude and get structured JSON extraction.

    Args:
        text: The paper text or content to analyze.
        prompt: System prompt describing what to extract.
        model: Claude model to use.
        max_tokens: Maximum response tokens.
        temperature: Sampling temperature (0 for deterministic).

    Returns:
        Parsed JSON dict from Claude's response.
    """
    client = get_client()
    start = time.time()

    response = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        temperature=temperature,
        system=prompt,
        messages=[{"role": "user", "content": text}],
    )

    elapsed = time.time() - start
    result_text = response.content[0].text

    # Log cost
    _log_cost(
        model=model,
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
        elapsed_seconds=elapsed,
        purpose=prompt[:80],
    )

    # Parse JSON from response (handle markdown code blocks)
    return _parse_json_response(result_text)


def compare_images(
    image_path_a: str,
    image_path_b: str,
    prompt: str,
    model: str = "claude-sonnet-4-20250514",
) -> dict:
    """Use Claude vision to compare two images (e.g., published vs reproduced figure).

    Args:
        image_path_a: Path to first image (published figure).
        image_path_b: Path to second image (reproduced figure).
        prompt: Instructions for comparison.

    Returns:
        Parsed JSON with comparison results.
    """
    import base64

    client = get_client()

    def encode_image(path: str) -> tuple[str, str]:
        ext = Path(path).suffix.lower()
        media_types = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                       ".gif": "image/gif", ".webp": "image/webp", ".pdf": "image/pdf"}
        media_type = media_types.get(ext, "image/png")
        with open(path, "rb") as f:
            data = base64.standard_b64encode(f.read()).decode("utf-8")
        return media_type, data

    mt_a, data_a = encode_image(image_path_a)
    mt_b, data_b = encode_image(image_path_b)

    start = time.time()
    response = client.messages.create(
        model=model,
        max_tokens=2048,
        temperature=0.0,
        messages=[{
            "role": "user",
            "content": [
                {"type": "text", "text": "Image A (published):"},
                {"type": "image", "source": {"type": "base64", "media_type": mt_a, "data": data_a}},
                {"type": "text", "text": "Image B (reproduced):"},
                {"type": "image", "source": {"type": "base64", "media_type": mt_b, "data": data_b}},
                {"type": "text", "text": prompt},
            ],
        }],
    )

    elapsed = time.time() - start
    _log_cost(
        model=model,
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
        elapsed_seconds=elapsed,
        purpose="image_comparison",
    )

    return _parse_json_response(response.content[0].text)


def _parse_json_response(text: str) -> dict:
    """Extract JSON from Claude's response, handling markdown code blocks."""
    # Try direct parse first
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try extracting from ```json ... ``` blocks
    if "```json" in text:
        start = text.index("```json") + 7
        end = text.index("```", start)
        return json.loads(text[start:end].strip())

    if "```" in text:
        start = text.index("```") + 3
        end = text.index("```", start)
        return json.loads(text[start:end].strip())

    raise ValueError(f"Could not parse JSON from response: {text[:200]}...")


def _log_cost(model: str, input_tokens: int, output_tokens: int,
              elapsed_seconds: float, purpose: str):
    """Append a cost record to the JSONL log."""
    # Approximate pricing (per 1M tokens)
    pricing = {
        "claude-sonnet-4-20250514": {"input": 3.0, "output": 15.0},
        "claude-opus-4-20250514": {"input": 15.0, "output": 75.0},
        "claude-haiku-4-20250514": {"input": 0.80, "output": 4.0},
    }
    rates = pricing.get(model, {"input": 3.0, "output": 15.0})
    cost = (input_tokens * rates["input"] + output_tokens * rates["output"]) / 1_000_000

    record = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "model": model,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cost_usd": round(cost, 6),
        "elapsed_seconds": round(elapsed_seconds, 2),
        "purpose": purpose,
    }

    COST_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(COST_LOG, "a") as f:
        f.write(json.dumps(record) + "\n")
