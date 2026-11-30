from __future__ import annotations

from pathlib import Path

ST_MODELS = {"BAAI/bge-large-zh-v1.5"}
BGE_QUERY_INSTRUCTION = "为这个句子生成表示以用于检索相关文章："


def needs_sentence_transformers(model_name: str, device: str | None = None) -> bool:
    """fastembed has no GPU path; large models and explicit CUDA use ST."""
    return model_name in ST_MODELS or bool(device and device != "cpu")


def resolve_device(device: str | None = None) -> str:
    """Pick an explicit device, falling back to CPU when CUDA is unavailable."""
    if device:
        return device
    try:
        import torch

        return "cuda" if torch.cuda.is_available() else "cpu"
    except ImportError:
        return "cpu"


class SentenceTransformerEncoder:
    """Sentence-transformers adapter for models not supported by fastembed."""

    def __init__(
        self,
        model_id: str,
        cache_dir: str | None = None,
        *,
        device: str | None = None,
        batch_size: int = 32,
        fp16: bool = False,
    ) -> None:
        from sentence_transformers import SentenceTransformer

        self.model_id = model_id
        path = Path(cache_dir or "") / model_id.rsplit("/", 1)[-1]
        target = resolve_device(device)
        self.device = target
        self.model = SentenceTransformer(str(path) if path.is_dir() else model_id, device=target)
        if fp16 and target == "cuda":
            self.model.half()
        self.batch_size = batch_size
        self.dim = int(self.model.get_sentence_embedding_dimension())

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        return self.model.encode(
            list(texts),
            normalize_embeddings=True,
            batch_size=self.batch_size,
            show_progress_bar=False,
        ).tolist()

    def embed_query(self, text: str) -> list[float]:
        # BGE retrieval models expect the query instruction; passages stay raw.
        query = f"{BGE_QUERY_INSTRUCTION}{text}" if "bge" in self.model_id.lower() else text
        return self.embed_passages([query])[0]


__all__ = [
    "ST_MODELS",
    "SentenceTransformerEncoder",
    "needs_sentence_transformers",
    "resolve_device",
]
