"""Chunk every document with both strategies, tag each chunk with registry metadata, save as JSONL."""
import json

from psycopg.rows import dict_row

from chunking import chunk_by_section, chunk_fixed
from db import PROJECT_ROOT, get_connection
from extract_text import DOCS_DIR, extract_text

OUTPUT = PROJECT_ROOT / "data/chunks/chunks.jsonl"


def load_registry():
    """Return the document registry from the database, keyed by file name."""
    with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT * FROM document_registry")
        return {row["file_name"]: row for row in cur.fetchall()}


def main():
    registry = load_registry()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    counts = {"fixed": 0, "section": 0}

    with open(OUTPUT, "w", encoding="utf-8") as out:
        for path in sorted(DOCS_DIR.iterdir()):
            doc = registry[path.name]
            lines = extract_text(path)
            for strategy, chunks in (("fixed", chunk_fixed(lines)), ("section", chunk_by_section(lines))):
                for number, chunk in enumerate(chunks, start=1):
                    record = {
                        "chunk_id": f"{doc['document_id']}-{strategy}-{number:03d}",
                        "strategy": strategy,
                        "document_id": doc["document_id"],
                        "title": doc["title"],
                        "policy_id": doc["policy_id"],
                        "version": doc["version"],
                        "status": doc["status"],
                        "section": chunk["section"],
                        "product_scope": doc["product_scope"].split(";"),
                        "region_scope": doc["region_scope"],
                        "document_type": doc["document_type"],
                        "text": chunk["text"],
                    }
                    out.write(json.dumps(record) + "\n")
                    counts[strategy] += 1

    print(f"Saved {counts['fixed']} fixed and {counts['section']} section chunks to {OUTPUT.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
