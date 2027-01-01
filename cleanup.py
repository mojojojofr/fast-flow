"""Conservative, offline edits. Keep ambiguous intensifiers and grammatical repeats."""
import re

FILLER = re.compile(r"(?<![\w-])(?:u+h+|u+m+|e+rm+|e+rr+m+)(?![\w-])[, …-]*", re.I)
WORD = re.compile(r"[\w]+(?:['’\-][\w]+)*")
KEEP = set("had that very really so much more far too no yes bye go never can do was is it like well right now".split())
DAY = r"(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|today|tomorrow|yesterday)"
CORRECTION = re.compile(rf"\b{DAY}[, .—-]+(?:no|sorry|I mean|actually|sorry I mean)[, .—-]+({DAY})\b", re.I)


def dedupe(text):
    words = list(WORD.finditer(text))
    tokens = [m.group().casefold() for m in words]
    chunks = []
    start = i = 0
    while i < len(tokens):
        for size in range(min(12, (len(tokens) - i) // 2), 0, -1):
            if tokens[i:i+size] != tokens[i+size:i+2*size]:
                continue
            if size == 1 and (tokens[i] in KEEP or not tokens[i].isalpha()):
                continue
            gap = text[words[i+size-1].end():words[i+size].start()]
            if not re.fullmatch(r"[ ,…—-]+", gap):
                continue
            if re.search(r"[.!?;:]", text[words[i].start():words[i+2*size-1].end()]):
                continue
            chunks.append(text[start:words[i].start()])
            i += size
            start = words[i].start()
            break
        else:
            i += 1
    return "".join(chunks) + text[start:]


def tidy(text):
    text = FILLER.sub("", text).strip()
    text = re.sub(r"\s+([.!?,])", r"\1", text)
    text = re.sub(r",([.!?])", r"\1", text)
    text = re.sub(r"^[.,… ]+", "", text)
    text = CORRECTION.sub(r"\1", text)
    text = dedupe(text)
    if not WORD.search(text):
        return ""
    if text[:1].islower() and text[:2].islower():
        text = text[:1].upper() + text[1:]
    return text

# Repair explicit, adjacent corrections. Avoid treating every "no" as a command.
ATOM = r"(?:\d+(?::\d+)?(?:\.\d+)?|[A-Za-z]+(?:['-][A-Za-z]+)*)"
REPAIR = re.compile(
    rf"\b(?P<old>{ATOM})(?:[, .—-]+)(?:sorry,? I mean|no,? I mean|I mean|actually,? make that|make that|rather,? I mean|sorry|no|actually)[, .—-]+(?P<new>{ATOM})\b", re.I)
GROUPS = [
    "red orange yellow green blue purple pink gray grey black white brown",
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand",
    "monday tuesday wednesday thursday friday saturday sunday today tomorrow yesterday",
    "january february march april may june july august september october november december",
    "am pm", "morning afternoon evening night", "left right", "increase decrease",
]


def repair(text):
    def replace(match):
        old, new = match["old"], match["new"]
        a, b = old.lower(), new.lower()
        if a == b:
            return match[0]
        if old[0].isdigit() and new[0].isdigit():
            return new
        if any(a in g.split() and b in g.split() for g in GROUPS):
            return new
        if old.istitle() and new.istitle() and match.start() and a != 'i' and b != 'i':
            if re.search(r"\b(?:to|with|for|ask|tell|call|email|contact|from|invite|is|named|in)\s+$",
                         text[:match.start()], re.I):
                return new
        return match[0]
    text = REPAIR.sub(replace, text)
    # Keep the second version of a short phrase with a repeated lead-in.
    return re.sub(r"\b([\w']+(?: [\w']+){1,4}) [\w'-]+, (?:actually|sorry|no|I mean),? (\1 [\w'-]+)",
                  r"\2", text, flags=re.I)


# A speaker often inserts a modal or abandons an unfinished lead-in and
# immediately starts again. Require the same subject and a clear restart.
MODAL_RESTART = re.compile(
    r"\b(?P<subject>I|we) (?:should|would|could|might) "
    r"(?P<verb>think|say|suggest|guess|recommend|believe|prefer|want|like)"
    r"[, …—-]+(?P<restart>(?P=subject) (?P=verb)\b)", re.I)
INCOMPLETE = re.compile(
    r"\b(?P<subject>I|we) (?:want to|need to|would like to|was going to|were going to|"
    r"should|could|would|think that|feel that)[, …—-]+"
    r"(?P<restart>(?P=subject) (?:want|need|would|should|could|think|believe|feel|mean|will)\b)", re.I)
CONDITIONAL = re.compile(
    r"((?:^|[.!?] )(?:and |but )?if [^.!?;:]{5,180}?[\w'’]) "
    r"(?=(?:it|that|this) means\b)", re.I)


# Remove false starts only when another complete clause begins. In particular,
# "I want you to ..." is a single clause and must keep its original subject.
SUBJECT = r"(?:I|you|we|they|he|she|it)"
BREAK = r"[, …—–-]+"
FINITE = r"(?:want|need|think|prefer|would|will|should|might|could|can|am|are|was|were|have|had|do|did|mean|suggest|believe|intend|plan|hope|expect|guess|feel|try|like|decide|decided|wanted|needed)"
RESTART = re.compile(
    rf"\b(?P<s>I|you|we|they) (?:want|need|wanted|needed|plan|intend|try|tried|would like|was trying|were trying|was going|were going)(?: to)?"
    rf"{BREAK}(?=(?P=s) {FINITE}\b)", re.I)
SWITCH = re.compile(
    rf"\b(?:I|we|they|you) (?P<verb>want|need|wanted|needed|plan|intend)(?: to)?"
    rf"{BREAK}(?={SUBJECT} (?P=verb) to\b)", re.I)
REQUEST = re.compile(
    rf"\b(?:I|we) (?:was going|were going|was trying|were trying|would like|want|need) to"
    rf"{BREAK}(?=(?:can|could|would|will) you\b)", re.I)


def restarts(text):
    # Run before word-level tagging so a partial deletion cannot leave a
    # dangling pronoun. Preserve repeated numbers, negation and full sentences.
    text = FILLER.sub("", text).strip()
    text = re.sub(r"\b(think|believe|guess|hope|feel|suppose), (?=" + SUBJECT + r"\b)", r"\1 ", text, flags=re.I)
    text = re.sub(r"\blike(?:[, …—-]+like)+\b", "like", text, flags=re.I)
    text = re.sub(r"\b(is|are|was|were|am|should|could|would|can|will),? like,? (?=not\b|going to\b|trying to\b|really\b|just\b)", r"\1 ", text, flags=re.I)
    text = dedupe(text)
    # Only strip an isolated pronoun after an unfinished lead-in or a pause.
    text = re.sub(r"(?P<lead>\b(?:want|need|wanted|needed|to|should|could|would|was|were)"+BREAK+
                  r")"+SUBJECT+BREAK+r"(?="+SUBJECT+" "+FINITE+r"\b)",
                  r"\g<lead>", text, flags=re.I)
    for _ in range(2):
        text = RESTART.sub("", text)
        text = SWITCH.sub("", text)
        text = REQUEST.sub("", text)
    text = MODAL_RESTART.sub(r"\g<restart>", text)
    text = INCOMPLETE.sub(r"\g<restart>", text)
    return dedupe(text)


def punctuation(text):
    text = CONDITIONAL.sub(r"\1, ", text)
    return re.sub(r"(?<![\w/])i(?= (?:am|have|had|can|could|was|will|would|think|want|need|should|do|did)\b)", "I", text)
