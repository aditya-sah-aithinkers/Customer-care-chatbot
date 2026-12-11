"""Turns text into vectors (lists of 384 numbers) so we can search by meaning.

Two providers, chosen with the EMBEDDING_PROVIDER environment variable:

  fastembed (default)  A small real model that runs on your computer (BAAI/bge-small-en-v1.5).
                       First use downloads about 130 MB, then it works offline. No API key.
  hash                 A fake "embedder" for tests and offline work: it hashes words into
                       a vector. It matches shared words, NOT meaning. Never use it for the demo.

Texts that mean the same should end up with vectors that point the same way.
"""

import hashlib
import math
import os
import re

DIM = 384
DEFAULT_MODEL = "BAAI/bge-small-en-v1.5"

STOPWORDS = {
    "a",
    "an",
    "the",
    "and",
    "or",
    "of",
    "to",
    "in",
    "on",
    "for",
    "is",
    "are",
    "was",
    "were",
    "be",
    "been",
    "it",
    "its",
    "this",
    "that",
    "these",
    "those",
    "i",
    "me",
    "my",
    "we",
    "our",
    "you",
    "your",
    "do",
    "does",
    "did",
    "can",
    "could",
    "will",
    "would",
    "should",
    "how",
    "what",
    "when",
    "where",
    "why",
    "who",
    "which",
    "with",
    "as",
    "at",
    "by",
    "from",
    "if",
    "so",
    "but",
    "not",
    "no",
    "have",
    "has",
    "had",
    "get",
    "got",
    "there",
    "about",
    "any",
    "than",
    "then",
}


def tokenize(text):
    """Lowercase words without stopwords, with a very crude stemmer (refunds -> refund)."""
    words = []
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if word in STOPWORDS or len(word) < 2:
            continue
        for suffix in ("ing", "ed", "es", "s"):
            if word.endswith(suffix) and len(word) - len(suffix) >= 4:
                word = word[: -len(suffix)]
                break
        words.append(word)
    return words


class HashEmbedder:
    name = "hash"

    def _vector(self, text):
        vec = [0.0] * DIM
        words = tokenize(text)
        grams = [(w, 1.0) for w in words] + [
            (f"{a}_{b}", 0.5) for a, b in zip(words, words[1:], strict=False)
        ]
        for gram, weight in grams:
            h = int(hashlib.md5(gram.encode()).hexdigest(), 16)
            vec[h % DIM] += weight if (h >> 100) & 1 else -weight
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

    def embed_documents(self, texts):
        return [self._vector(t) for t in texts]

    def embed_query(self, text):
        return self._vector(text)


class FastEmbedder:
    def __init__(self, model_name):
        from fastembed import TextEmbedding  # imported here so 'hash' mode needs no download

        self.name = f"fastembed:{model_name}"
        # FASTEMBED_CACHE_PATH points at a shared volume in Docker, so the model is
        # downloaded once and reused by the init step and the knowledge server.
        cache_dir = os.getenv("FASTEMBED_CACHE_PATH")
        options = {"cache_dir": cache_dir} if cache_dir else {}
        self._model = TextEmbedding(model_name=model_name, **options)

    def embed_documents(self, texts):
        return [[float(x) for x in vec] for vec in self._model.embed(list(texts))]

    def embed_query(self, text):
        # query_embed adds the instruction prefix the bge models expect for questions
        return [float(x) for x in next(iter(self._model.query_embed(text)))]


_cache = {}


def get_embedder():
    provider = os.getenv("EMBEDDING_PROVIDER", "fastembed").lower()
    model = os.getenv("EMBEDDING_MODEL", DEFAULT_MODEL)
    key = (provider, model)
    if key not in _cache:
        if provider == "hash":
            _cache[key] = HashEmbedder()
        elif provider == "fastembed":
            _cache[key] = FastEmbedder(model)
        else:
            raise ValueError("EMBEDDING_PROVIDER must be 'fastembed' or 'hash'")
    return _cache[key]


def to_pgvector(vec):
    """Format a vector for Postgres: '[0.1,0.2,...]' (used with %s::vector)."""
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"
