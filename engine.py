"""Offline stereo audio selection, transcription and optional text editing."""
import json
import os
from pathlib import Path
from runtime_paths import DATA
import re
import sys
from cleanup import tidy, repair, restarts, punctuation

os.environ["HF_HUB_OFFLINE"] = "1"
MODEL = DATA / "models/parakeet"
CONFIG = Path.home() / ".config/fast-flow/replacements.json"


def clean(text, replacements, editor=None, grammar=None):
    text = " ".join(text.split())
    if not CONFIG.with_name("verbatim").exists():
        fixed = repair(restarts(text))
        if editor:
            fixed = editor.edit(fixed)
        text = punctuation(tidy(fixed)) or text
        if grammar:
            try:
                text = grammar.correct(text) or text
            except Exception:
                pass
    for phrase, replacement in replacements.items():
        if phrase.strip():
            text = re.sub(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)",
                          lambda _: replacement, text, flags=re.I)
    return text.strip()


def prepare(pcm, channels):
    import numpy as np
    data = np.frombuffer(pcm, dtype="<i2").reshape(-1,channels).astype(np.float32)
    if len(data) < 800:
        return None
    data -= data.mean(axis=0)
    # Avoid stereo cancellation on laptop microphone arrays.
    audio = data[:, int(np.argmax(np.mean(data*data,axis=0)))]
    peak = float(np.max(np.abs(audio)))
    if peak < 5:
        return None
    return np.clip(audio * min(24, 23000/peak) / 32768, -1, 1)


def chunks(audio):
    import numpy as np
    # Bound memory on long notes. Choose the quietest 80 ms near the seam.
    while len(audio) > 28*16000:
        windows = audio[20*16000:27*16000].reshape(-1,640)
        energy = np.mean(windows**2,axis=1)
        cut = 20*16000 + (1+int(np.argmin(energy[1:]+energy[:-1])))*640
        yield audio[:cut]
        audio = audio[cut:]
    yield audio


def recognizer():
    import sherpa_onnx
    return sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=str(MODEL/"encoder.int8.onnx"), decoder=str(MODEL/"decoder.int8.onnx"),
        joiner=str(MODEL/"joiner.int8.onnx"), tokens=str(MODEL/"tokens.txt"),
        num_threads=5, feature_dim=128, model_type="nemo_transducer")


def transcribe(model, audio):
    import numpy as np
    result = []
    for part in chunks(audio):
        stream = model.create_stream()
        stream.accept_waveform(16000, np.pad(part, (1600, 3200)))
        model.decode_stream(stream)
        if stream.result.text.strip():
            result.append(stream.result.text.strip())
    return " ".join(result)


def serve():
    model = recognizer()
    try:
        from editor import Editor
        editor = Editor()
    except Exception as exc:
        print("Editor unavailable:", type(exc).__name__, file=sys.stderr)
        editor = None
    try:
        from grammar import Grammar
        grammar = Grammar()
    except Exception as exc:
        print("Grammar unavailable:", type(exc).__name__, file=sys.stderr)
        grammar = None
    stream = sys.stdin.buffer
    while header := stream.readline():
        size, channels = map(int, header.split())
        pcm = stream.read(size)
        try:
            audio = prepare(pcm, channels)
            del pcm
            raw = transcribe(model, audio) if audio is not None else ""
            result = {"raw":raw, "silent":audio is None}
            del audio
            try:
                words = json.loads(CONFIG.read_text()) if CONFIG.exists() else {}
                result["text"] = clean(raw, words, editor, grammar) if raw else ""
            except Exception:
                result["text"] = raw
        except Exception as exc:
            result = {"error": str(exc)}
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    serve()
