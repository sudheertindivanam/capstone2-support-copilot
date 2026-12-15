"""Turn text into embeddings with Ollama (two models, to compare)."""
import json
import os
import urllib.request

import db  # noqa: F401  (importing db loads the .env settings)

MODELS = {
    "nomic": {
        "name": "nomic-embed-text",
        "doc_prefix": "search_document: ",
        "query_prefix": "search_query: ",
    },
    "qwen": {
        "name": "qwen3-embedding:4b",
        "doc_prefix": "",
        "query_prefix": "Instruct: Given a customer support question, retrieve policy passages that answer it\nQuery: ",
    },
}


def embed(texts, model, kind="document"):
    """Return one embedding per text. kind is 'document' or 'query'."""
    settings = MODELS[model]
    prefix = settings["doc_prefix"] if kind == "document" else settings["query_prefix"]
    body = json.dumps({"model": settings["name"], "input": [prefix + t for t in texts]}).encode()
    request = urllib.request.Request(
        os.environ["OLLAMA_URL"] + "/api/embed", data=body, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.load(response)["embeddings"]
