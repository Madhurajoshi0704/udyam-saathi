"""Embeddings behind an adapter.

`HashingEmbedder` is a keyless stand-in: character 3-grams hashed into 768
dimensions. It captures spelling overlap (works across Devanagari and Latin),
not meaning. Only the keyless mock mode relies on it. To use a real multilingual
embedding model, change `get_embedder()`.
"""
import hashlib
import math
import unicodedata

DIM = 768


def normalize_text(text: str) -> str:
    from app.services.indian_numbers import to_ascii_digits

    return " ".join(to_ascii_digits(unicodedata.normalize("NFC", text)).lower().split())


class HashingEmbedder:
    name = "hashing-3gram-v1"

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * DIM
        t = f"  {normalize_text(text)}  "
        for i in range(len(t) - 2):
            gram = t[i : i + 3]
            h = int.from_bytes(hashlib.blake2b(gram.encode(), digest_size=8).digest(), "big")
            vec[h % DIM] += 1.0 if (h >> 63) & 1 else -1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]


def get_embedder() -> HashingEmbedder:
    return HashingEmbedder()
