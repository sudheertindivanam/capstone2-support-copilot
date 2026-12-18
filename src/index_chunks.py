"""Load the chunks into PostgreSQL, with embeddings from both models."""
import json

from db import PROJECT_ROOT, get_connection
from embeddings import MODELS, embed

CHUNKS_FILE = PROJECT_ROOT / "data/chunks/chunks.jsonl"
BATCH_SIZE = 16


def to_vector(values):
    """Format a list of numbers the way pgvector expects: '[0.1,0.2,...]'."""
    return "[" + ",".join(str(v) for v in values) + "]"


def main():
    with open(CHUNKS_FILE, encoding="utf-8") as f:
        chunks = [json.loads(line) for line in f]
    texts = [chunk["text"] for chunk in chunks]

    vectors = {}
    for model in MODELS:
        vectors[model] = []
        for start in range(0, len(texts), BATCH_SIZE):
            vectors[model].extend(embed(texts[start:start + BATCH_SIZE], model))
        print(f"Embedded {len(texts)} chunks with {MODELS[model]['name']}")

    with get_connection() as conn:
        conn.execute("TRUNCATE chunks")
        for chunk, nomic, qwen in zip(chunks, vectors["nomic"], vectors["qwen"]):
            conn.execute(
                """INSERT INTO chunks (chunk_id, strategy, document_id, title, policy_id, version, status,
                       section, product_scope, region_scope, document_type, text, embedding_nomic, embedding_qwen)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::vector, %s::vector)""",
                (chunk["chunk_id"], chunk["strategy"], chunk["document_id"], chunk["title"], chunk["policy_id"],
                 chunk["version"], chunk["status"], chunk["section"], chunk["product_scope"],
                 chunk["region_scope"], chunk["document_type"], chunk["text"], to_vector(nomic), to_vector(qwen)),
            )
    print(f"Stored {len(chunks)} chunks in the database")


if __name__ == "__main__":
    main()
