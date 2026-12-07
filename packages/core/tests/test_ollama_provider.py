import json

import httpx
import pytest

from nasim.chat.models import ChatTurn
from nasim.chat.providers import build_chat_provider
from nasim.errors import ProviderError


def test_local_provider_posts_to_loopback_and_streams_real_protocol() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        assert request.url == "http://127.0.0.1:11434/api/chat"
        assert "Authorization" not in request.headers
        body = json.loads(request.content)
        assert body["messages"][0] == {"role": "system", "content": "فارسی"}
        assert body["model"] == "local-test" and body["options"]["num_predict"] == 20
        event = {"message": {"role": "assistant", "content": "پاسخ"}, "done": True}
        return httpx.Response(200, text=json.dumps(event) + "\n")

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        provider = build_chat_provider("ollama", None, "local-test", client)
        turns = [ChatTurn("user", "سلام")]
        assert provider.complete("فارسی", turns, max_tokens=20) == "پاسخ"
        assert list(provider.complete_stream("فارسی", turns, max_tokens=20)) == ["پاسخ"]


def test_invalid_output_is_never_a_fake_reply() -> None:
    with httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json={}))
    ) as client:
        provider = build_chat_provider("ollama", None, "local-test", client)
        with pytest.raises(ProviderError):
            provider.complete("فارسی", [])
