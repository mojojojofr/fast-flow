"""Local deletion tagger. Only high-confidence, limited edits are accepted."""
from pathlib import Path
import re

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

MODEL = Path(__file__).resolve().parent / "models/editor"
PROTECTED = re.compile(r"\d|[@/]|\b(?:no|not|never|don't|cannot|can't|won't|without|except|only|must|very|really|had|that)\b|n't\b", re.I)


class Editor:
    def __init__(self):
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 3
        opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self.model = ort.InferenceSession(str(MODEL / "model_quantized.onnx"), opts,
                                          providers=["CPUExecutionProvider"])
        self.tokenizer = Tokenizer.from_file(str(MODEL / "tokenizer.json"))

    def edit(self, text):
        words = text.split()
        if len(words) < 3:
            return text
        if len(words) > 160:
            return " ".join(self.edit(" ".join(words[i:i+140])) for i in range(0,len(words),140))
        encoding = self.tokenizer.encode(words, is_pretokenized=True)
        if len(encoding.ids) > 512:
            return text
        scores = self.model.run(None, {
            "input_ids": np.array([encoding.ids], dtype=np.int64),
            "attention_mask": np.array([encoding.attention_mask], dtype=np.int64),
        })[0][0]
        probs = np.exp(scores - scores.max(axis=1, keepdims=True))
        probs /= probs.sum(axis=1, keepdims=True)
        labels = [0]*len(words)
        previous = None
        for i, word_id in enumerate(encoding.word_ids):
            if word_id is not None and word_id != previous and probs[i].max() >= .96:
                labels[word_id] = int(probs[i].argmax())
            previous = word_id
        removed = {i for i, label in enumerate(labels) if label == 1}
        if not removed or len(removed) > max(2, len(words)*.35):
            return text
        # A single unsafe deletion rejects the entire proposed edit.
        for i in removed:
            w = words[i]
            if (PROTECTED.search(w) or w.endswith((".", "!", "?")) or
                    (i and w[0].isupper() and w.lower().strip(",") not in ("i","um","uh"))):
                return text
        result = []
        for i, w in enumerate(words):
            if i in removed:
                continue
            if labels[i] == 2 and i+1 in removed:
                w = w.rstrip(",")
            if labels[i] == 3 and not result:
                w = w[:1].upper()+w[1:]
            result.append(w)
        return " ".join(result) or text
