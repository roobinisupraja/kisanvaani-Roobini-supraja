"""Configurable embedding interface and local multilingual E5 ONNX provider."""

import hashlib
import os
from pathlib import Path
from typing import Protocol

import httpx
import numpy as np
import onnxruntime as ort
from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer

MODEL_ID = "Xenova/multilingual-e5-small"
MODEL_REVISION = "761b726dd34fb83930e26aab4e9ac3899aa1fa78"
MODEL_FILE = "onnx/model_quantized.onnx"


class Embedder(Protocol):
    dimension: int
    fingerprint: str

    def encode(self, texts: list[str], *, query: bool = False) -> list[list[float]]: ...


class E5Embedder:
    """Generate normalized, masked-mean pooled E5 embeddings on CPU."""

    def __init__(self, tokenizer_path: Path, model_path: Path):
        self._tokenizer = Tokenizer.from_file(str(tokenizer_path))
        self._tokenizer.enable_truncation(max_length=512)
        self._tokenizer.enable_padding(pad_id=self._tokenizer.token_to_id("<pad>"), pad_token="<pad>")
        options = ort.SessionOptions()
        options.intra_op_num_threads = int(os.getenv("RAG_ONNX_THREADS", "2"))
        self._model = ort.InferenceSession(str(model_path), sess_options=options,
                                           providers=["CPUExecutionProvider"])
        self._inputs = {item.name for item in self._model.get_inputs()}
        self._output = next(item for item in self._model.get_outputs() if item.name == "last_hidden_state")
        self.dimension = int(self._output.shape[-1])
        with model_path.open("rb") as model:
            weight_hash = hashlib.file_digest(model, "sha256").hexdigest()
        tokenizer_hash = hashlib.sha256(tokenizer_path.read_bytes()).hexdigest()
        self.fingerprint = f"e5-mean-v1:{weight_hash}:{tokenizer_hash}"

    def encode(self, texts: list[str], *, query: bool = False) -> list[list[float]]:
        if not texts:
            return []
        prefix = "query: " if query else "passage: "
        vectors = []
        for offset in range(0, len(texts), 8):
            tokens = self._tokenizer.encode_batch([prefix + text for text in texts[offset:offset + 8]])
            arrays = {
                "input_ids": np.asarray([token.ids for token in tokens], dtype=np.int64),
                "attention_mask": np.asarray([token.attention_mask for token in tokens], dtype=np.int64),
                "token_type_ids": np.asarray([token.type_ids for token in tokens], dtype=np.int64),
            }
            states = self._model.run([self._output.name], {key: arrays[key] for key in self._inputs})[0]
            mask = arrays["attention_mask"][..., None].astype(np.float32)
            pooled = (states * mask).sum(axis=1) / mask.sum(axis=1)
            vectors.extend((pooled / np.linalg.norm(pooled, axis=1, keepdims=True)).tolist())
        return vectors


class HTTPEmbedder:
    """Use an explicitly configured endpoint with an OpenAI-compatible embedding contract."""

    def __init__(self, endpoint: str, model: str, dimension: int, api_key: str | None):
        if dimension < 1:
            raise ValueError("HTTP embedding dimension must be positive")
        url = httpx.URL(endpoint)
        if url.scheme != "https" and not (
            url.scheme == "http" and url.host in {"127.0.0.1", "localhost", "::1"}
        ):
            raise ValueError("HTTP embeddings require HTTPS or a loopback endpoint")
        if url.username or url.password or url.query:
            raise ValueError("Set embedding credentials in RAG_EMBEDDING_API_KEY")
        self.endpoint = url
        self.model = model
        self.dimension = dimension
        self.headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        identity = f"{url}|{model}|{dimension}"
        self.fingerprint = "http-v1:" + hashlib.sha256(identity.encode()).hexdigest()

    def encode(self, texts: list[str], *, query: bool = False) -> list[list[float]]:
        if not texts:
            return []
        try:
            response = httpx.post(self.endpoint, headers=self.headers, timeout=30,
                                  json={"model": self.model, "input": texts})
            response.raise_for_status()
            records = sorted(response.json()["data"], key=lambda record: record["index"])
            if [record["index"] for record in records] != list(range(len(texts))):
                raise ValueError("Response indices do not match input indices")
            vectors = np.asarray([record["embedding"] for record in records], dtype=np.float32)
            norms = np.linalg.norm(vectors, axis=1, keepdims=True)
            if (vectors.shape != (len(texts), self.dimension)
                    or not np.isfinite(norms).all() or not (norms > 0).all()):
                raise ValueError("Response contains invalid vectors")
        except (httpx.HTTPError, ValueError, TypeError, KeyError) as exc:
            raise RuntimeError(f"Embedding endpoint returned a request or data error ({type(exc).__name__})") from None
        return (vectors / norms).tolist()


def embedding_from_environment() -> Embedder:
    """Load local weights or download the configured model into the HF cache."""
    provider = os.getenv("RAG_EMBEDDING_PROVIDER", "e5-onnx")
    if provider == "http":
        return HTTPEmbedder(
            os.environ["RAG_EMBEDDING_ENDPOINT"],
            os.environ["RAG_EMBEDDING_MODEL"],
            int(os.environ["RAG_EMBEDDING_DIMENSION"]),
            os.getenv("RAG_EMBEDDING_API_KEY"),
        )
    if provider != "e5-onnx":
        raise ValueError(f"Unsupported RAG embedding provider: {provider}")
    filename = os.getenv("RAG_EMBEDDING_FILE", MODEL_FILE)
    directory = os.getenv("RAG_EMBEDDING_DIR")
    if directory:
        model_dir = Path(directory)
        return E5Embedder(model_dir / "tokenizer.json", model_dir / filename)
    repo = os.getenv("RAG_EMBEDDING_MODEL", MODEL_ID)
    revision = os.getenv("RAG_EMBEDDING_REVISION", MODEL_REVISION)
    tokenizer = Path(hf_hub_download(repo, "tokenizer.json", revision=revision))
    weights = Path(hf_hub_download(repo, filename, revision=revision))
    return E5Embedder(tokenizer, weights)
