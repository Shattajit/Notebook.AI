"""Print cosine similarity of sample questions against a passage using the configured embedder.

Use it to re-calibrate RETRIEVAL_MIN_SIMILARITY after changing EMBEDDING_MODEL:
  docker compose exec worker python scripts/measure_similarity.py
"""

import asyncio

from app.core.config import get_settings
from app.modules.knowledge.infrastructure import build_embedding_provider

s = get_settings()
e = build_embedding_provider(s)
doc = "Ocean tides are caused mainly by the gravitational pull of the moon on the water of the Earth. The sun also influences tides, but its effect is smaller than the moon's effect. Spring tides occur when the sun, moon and Earth line up, producing the highest high tides."
qs = {
    "REL what causes ocean tides?": "What causes ocean tides?",
    "REL why is the moon important": "Why does the moon matter for the sea?",
    "REL summarize the sources": "Summarize the key points of my sources",
    "REL main topics": "What are the main topics covered?",
    "REL list terms": "List the important terms and what they mean",
    "OFF quarterly revenue": "What is the quarterly revenue forecast for the sales department?",
    "OFF bake bread": "How do I bake sourdough bread?",
    "OFF capital of france": "What is the capital of France?",
    "OFF python sort": "How do I sort a list in Python?",
}


async def main():
    d = (await e.embed_documents([doc]))[0]
    for k, q in qs.items():
        v = await e.embed_query(q)
        print(f"{sum(a * b for a, b in zip(d, v, strict=True)):.3f}  {k}")


asyncio.run(main())
