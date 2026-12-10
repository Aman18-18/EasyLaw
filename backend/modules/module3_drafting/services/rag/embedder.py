from functools import lru_cache

import numpy as np
import torch
from sentence_transformers import SentenceTransformer


MODEL_ID = "intfloat/multilingual-e5-base"
MODEL_REVISION = "d128750597153bb5987e10b1c3493a34e5a4502a"
VECTOR_DIMENSION = 768
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"


class E5Embedder:
    model_id = MODEL_ID
    model_revision = MODEL_REVISION
    dimension = VECTOR_DIMENSION

    def __init__(self):
        self._model = SentenceTransformer(
            MODEL_ID,
            revision=MODEL_REVISION,
            device=DEVICE,
        )

    def encode_documents(self, texts):
        return np.asarray(
            self._model.encode(
                [f"passage: {text}" for text in texts],
                batch_size=4,
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False,
            ),
            dtype=np.float32,
        )

    def encode_query(self, text):
        return np.asarray(
            self._model.encode(
                [f"query: {text}"],
                batch_size=1,
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False,
            )[0],
            dtype=np.float32,
        )


@lru_cache(maxsize=1)
def get_embedder():
    return E5Embedder()
