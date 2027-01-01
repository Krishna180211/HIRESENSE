import os

# Keep numerical libraries within Render Free's CPU limits.
for variable in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[variable] = "1"

from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer


class ONNXEmbeddingModel:
    """SentenceTransformer-compatible adapter for all-MiniLM-L6-v2."""

    def __init__(self, model_dir=None):
        configured_model_dir = (
            model_dir or os.getenv("HIRESENSE_ONNX_MODEL_DIR", "deployment_model")
        )

        self.model_dir = Path(configured_model_dir)

        if not self.model_dir.is_absolute():
            self.model_dir = Path(__file__).resolve().parent / self.model_dir

        model_path = self.model_dir / "model_fp32.onnx"
        tokenizer_path = self.model_dir / "tokenizer.json"

        if not model_path.is_file():
            raise FileNotFoundError(f"ONNX model not found: {model_path}")

        if not tokenizer_path.is_file():
            raise FileNotFoundError(f"Tokenizer not found: {tokenizer_path}")

        self.tokenizer = Tokenizer.from_file(str(tokenizer_path))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding(length=256)

        session_options = ort.SessionOptions()
        session_options.intra_op_num_threads = 1
        session_options.inter_op_num_threads = 1
        session_options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL

        self.session = ort.InferenceSession(
            str(model_path),
            sess_options=session_options,
            providers=["CPUExecutionProvider"]
        )

        self.output_name = self.session.get_outputs()[0].name
        self.max_seq_length = 256
        self.embedding_dimension = 384

    def encode(
        self,
        sentences,
        batch_size=32,
        show_progress_bar=False,
        normalize_embeddings=True
    ):
        single_input = isinstance(sentences, str)

        if single_input:
            sentences = [sentences]
        else:
            sentences = list(sentences)

        if not sentences:
            return np.empty((0, 384), dtype=np.float32)

        if batch_size < 1:
            raise ValueError("batch_size must be at least 1")

        all_embeddings = []

        for start in range(0, len(sentences), batch_size):
            batch = sentences[start:start + batch_size]

            encodings = self.tokenizer.encode_batch(
                [str(text) for text in batch]
            )

            input_ids = np.asarray(
                [item.ids for item in encodings], dtype=np.int64
            )
            attention_mask = np.asarray(
                [item.attention_mask for item in encodings],
                dtype=np.int64
            )
            token_type_ids = np.asarray(
                [item.type_ids for item in encodings],
                dtype=np.int64
            )

            hidden_states = self.session.run(
                [self.output_name],
                {
                    "input_ids": input_ids,
                    "attention_mask": attention_mask,
                    "token_type_ids": token_type_ids
                }
            )[0]

            mask = attention_mask.astype(np.float32)[..., None]

            pooled = (
                (hidden_states * mask).sum(axis=1)
                / np.maximum(mask.sum(axis=1), 1e-9)
            )

            if normalize_embeddings:
                norms = np.linalg.norm(pooled, axis=1, keepdims=True)
                pooled = pooled / np.maximum(norms, 1e-12)

            all_embeddings.append(pooled.astype(np.float32))

        embeddings = np.concatenate(all_embeddings, axis=0)

        return embeddings[0] if single_input else embeddings
