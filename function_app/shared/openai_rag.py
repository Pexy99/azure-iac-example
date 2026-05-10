import os
import hashlib
import logging

from openai import AzureOpenAI


class OpenAiRag:
    def __init__(self, client: AzureOpenAI, chat_deployment: str, embedding_deployment: str):
        self.client = client
        self.chat_deployment = chat_deployment
        self.embedding_deployment = embedding_deployment

    @classmethod
    def from_env(cls) -> "OpenAiRag":
        endpoint = require_env("AZURE_OPENAI_ENDPOINT")
        key = require_env("AZURE_OPENAI_KEY")
        return cls(
            AzureOpenAI(
                azure_endpoint=endpoint,
                api_key=key,
                api_version=os.environ.get("AZURE_OPENAI_API_VERSION", "2024-10-21")
            ),
            require_env("AZURE_OPENAI_CHAT_DEPLOYMENT"),
            require_env("AZURE_OPENAI_EMBEDDING_DEPLOYMENT")
        )

    def embed(self, text: str) -> list[float]:
        dimensions = os.environ.get("AZURE_OPENAI_EMBEDDING_DIMENSIONS")
        dimension_count = int(dimensions or "1536")
        kwargs = {
            "model": self.embedding_deployment,
            "input": text
        }
        if dimensions:
            kwargs["dimensions"] = dimension_count
        try:
            response = self.client.embeddings.create(**kwargs)
            return response.data[0].embedding
        except Exception:
            if os.environ.get("ALLOW_LOCAL_EMBEDDING_FALLBACK", "true").lower() != "true":
                raise
            logging.exception("Azure OpenAI embedding failed; using local deterministic fallback")
            return deterministic_embedding(text, dimension_count)

    def answer(self, question: str, matches: list[dict]) -> str:
        context = "\n\n".join(
            f"[{index + 1}] {item.get('content', '')}" for index, item in enumerate(matches)
        )
        response = self.client.chat.completions.create(
            model=self.chat_deployment,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "너는 서울 지하철 정보 챗봇이다. 제공된 context에 근거해서만 답한다. "
                        "실시간 정보가 부족하면 부족하다고 말하고, 역명과 노선명을 명확히 언급한다."
                    )
                },
                {
                    "role": "user",
                    "content": f"질문: {question}\n\ncontext:\n{context}"
                }
            ]
        )
        return response.choices[0].message.content or ""


def require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def deterministic_embedding(text: str, dimensions: int) -> list[float]:
    values = []
    seed = text.encode("utf-8")
    counter = 0
    while len(values) < dimensions:
        digest = hashlib.sha256(seed + counter.to_bytes(4, "big")).digest()
        for byte in digest:
            values.append((byte / 127.5) - 1.0)
            if len(values) == dimensions:
                break
        counter += 1
    norm = sum(value * value for value in values) ** 0.5
    return [value / norm for value in values]
