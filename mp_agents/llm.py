"""Claude 客户端封装。"""
from pathlib import Path

import anthropic

from config import ANTHROPIC_API_KEY, CLAUDE_MODEL

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY) if ANTHROPIC_API_KEY else anthropic.Anthropic()

KNOWLEDGE = (Path(__file__).parent / "knowledge" / "baohan.md").read_text(encoding="utf-8")


def ask(system: str, user: str, max_tokens: int = 16000) -> str:
    """单轮调用，长输出走流式避免超时。"""
    with client.messages.stream(
        model=CLAUDE_MODEL,
        max_tokens=max_tokens,
        thinking={"type": "adaptive"},
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user}],
    ) as stream:
        message = stream.get_final_message()
    return next((b.text for b in message.content if b.type == "text"), "")


def ask_fast(system: str, user: str, max_tokens: int = 2000) -> str:
    """短回复场景（公众号自动回复），低耗时低成本。"""
    message = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=max_tokens,
        thinking={"type": "adaptive"},
        output_config={"effort": "low"},
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user}],
    )
    return next((b.text for b in message.content if b.type == "text"), "")
