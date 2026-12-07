"""A paid-key-free, real inference check of the local NASIM demonstration stack."""

from __future__ import annotations

import argparse
import json
from urllib.request import Request, urlopen


def ask(origin: str, message: str, history: list[dict[str, str]]) -> dict[str, object]:
    req = Request(
        origin + "/v1/chat",
        data=json.dumps({"message": message, "history": history}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(req, timeout=100) as response:
        payload = json.load(response)
    if payload.get("provider") != "ollama":
        raise RuntimeError("Expected Ollama inference, not an echo test double")
    text = payload.get("reply_fa")
    if not isinstance(text, str) or not text.strip() or not any("آ" <= c <= "ی" for c in text):
        raise RuntimeError("Model did not return non-empty Persian-script text")
    return payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    question = "به فارسی، در یک جمله بگو غزل چیست."
    first = ask(args.origin, question, [])
    second = ask(
        args.origin,
        "به فارسی بگو حافظ به چه نوع شعری مشهور است.",
        [
            {"role": "user", "content": question},
            {"role": "assistant", "content": str(first["reply_fa"])[:400]},
        ],
    )
    if int(str(first["remaining_today"])) != int(str(second["remaining_today"])) + 1:
        raise RuntimeError("Two real turns did not consume the expected quota")
    print(f"Real model: {first['model']}; provider: ollama; two Persian-script turns passed")
