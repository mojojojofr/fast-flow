"""Sentence-level English grammar correction using a local GECToR tagger."""
import json
from pathlib import Path
import re
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parent / "models/grammar"
TOKEN = re.compile(r"\w+(?:['’]\w+)?|[^\w\s]")
PROTECT = re.compile(r"\d|\b(?:no|not|never|only|must|without|except)\b|n['’]t$", re.I)
FUNCTION = set("a an the at by for from in of on to with as is are was were be been being have has had do does did that than".split())


class Grammar:
    def __init__(self):
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 4
        opts.add_session_config_entry("session.intra_op.allow_spinning","0")
        opts.enable_cpu_mem_arena = False
        self.model = ort.InferenceSession(str(ROOT/"model.onnx"), opts, providers=["CPUExecutionProvider"])
        self.tokenizer = Tokenizer.from_file(str(ROOT/"tokenizer.json"))
        self.labels = json.loads((ROOT/"config.json").read_text())["id2label"]
        self.forms = {}
        with (ROOT/"verb-form-vocab.txt").open() as f:
            for line in f:
                pair, _, tag = line.strip().partition(":")
                src, _, dst = pair.partition("_")
                if dst and tag:
                    self.forms[src,tag] = dst

    def apply(self, word, action):
        base = word.lower()
        if base.endswith("n't") and action.startswith("$REPLACE_"):
            target = action[9:]
            for pair in ("doesn't don't","isn't aren't","hasn't haven't","wasn't weren't"):
                if {base,target} == set(pair.split()):
                    return target.capitalize() if word.istitle() else target
        if PROTECT.search(word) or (word.isupper() and len(word)>1):
            return word
        if action == "$DELETE":
            return "" if base in FUNCTION else word
        if action == "$TRANSFORM_CASE_CAPITAL":
            return word[:1].upper()+word[1:]
        if action.startswith("$APPEND_"):
            extra = action[8:]
            return word+" "+extra if extra in FUNCTION else word
        if action.startswith("$REPLACE_"):
            change = action[9:]
        elif action.startswith("$TRANSFORM_VERB_"):
            change = self.forms.get((base,action[16:]),word)
        elif action.startswith("$TRANSFORM_SUF_"):
            old, _, new = action[15:].partition("_")
            if not base.endswith(old) or len(base)<=len(old):
                return word
            change = base[:len(base)-len(old)]+new
        else:
            return word
        if not change or PROTECT.search(change) or not re.fullmatch(r"[\w']+", change):
            return word
        if word.istitle() and change != "I":
            change = change.capitalize()
        return change

    def rewrite(self, sentence):
        spans = list(TOKEN.finditer(sentence))
        if len(spans) < 3 or len(spans)>140 or re.search(r"[@/`]|\w+_\w+",sentence):
            return sentence
        words = [m.group().replace("’","'") for m in spans]
        enc = self.tokenizer.encode(words,is_pretokenized=True)
        if len(enc.ids)>384:
            return sentence
        ids = np.asarray([enc.ids],dtype=np.int64)
        scores = self.model.run(["logits_labels"], {"input_ids":ids,"attention_mask":np.ones_like(ids)})[0][0]
        changes = []
        for pos, i in enumerate(enc.word_ids):
            if i is None or enc.word_ids[pos-1] == i:
                continue
            logits = scores[pos]
            label = int(logits.argmax())
            if not label or 1 / np.exp(logits-logits[label]).sum() < .78:
                continue
            match = spans[i]
            word = match.group()
            if i and word.istitle() and word.lower() not in FUNCTION and len(word)>1:
                continue
            replacement = self.apply(word, self.labels[str(label)])
            if replacement != word:
                start,end = match.span()
                if not replacement and start and sentence[start-1]==" ":
                    start -= 1
                changes.append((start,end,replacement))
        for start,end,replacement in reversed(changes):
            sentence = sentence[:start]+replacement+sentence[end:]
        return sentence.strip()

    def correct(self, text):
        output = []
        for sentence in re.split(r"(?<=[.!?])\s+",text):
            for _ in range(2):
                changed = self.rewrite(sentence)
                if changed == sentence:
                    break
                sentence = changed
            output.append(sentence)
        return " ".join(output)
