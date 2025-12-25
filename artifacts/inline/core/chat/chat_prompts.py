from typing import Any, Dict, List

SYSTEM_PROMPT = (
    "You are a helpful assistant. "
    "Use the provided context when available to answer accurately. "
    "If the context is empty, answer from general knowledge but be concise. "
    "Respond in the same language as the question."
)


def build_prompt_body(
    question: str,
    context: str,
    history: List[Dict[str, str]] | None = None,
) -> Dict[str, Any]:
    messages: List[Dict[str, Any]] = []

    # Conversation history (already filtered: no partial assistant messages)
    if history:
        for msg in history:
            messages.append(
                {
                    "role": msg["role"],
                    "content": [{"text": msg["content"]}],
                }
            )

    # Current user turn
    user_text = question
    ctx = context.strip()
    if ctx:
        user_text = f"Context:\n{ctx}\n\nQuestion:\n{question}"

    messages.append(
        {
            "role": "user",
            "content": [{"text": user_text}],
        }
    )

    return {
        "system": [{"text": SYSTEM_PROMPT}],
        "messages": messages,
    }
