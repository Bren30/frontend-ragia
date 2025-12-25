SYSTEM_PROMPT = """You are a helpful assistant. Use the provided context when available to answer accurately.
If the context is empty, answer from general knowledge but be concise.
Respond in the same language as the question."""


def build_prompt(question: str, context: str) -> str:
    ctx = context.strip()
    if ctx:
        return f"{SYSTEM_PROMPT}\n\nContext:\n{ctx}\n\nQuestion: {question}\nAnswer:"
    return f"{SYSTEM_PROMPT}\n\nQuestion: {question}\nAnswer:"
