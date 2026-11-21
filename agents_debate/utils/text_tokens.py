"""Word tokens that work for Chinese (design 40, section 6).

Chinese has no spaces between words, so splitting on spaces makes a whole
clause one token. The rule, copied in agents_memory's recall_select: keep
Latin words as they are; for every run of Han characters add its overlapping
two-character pairs. A run of one character gives that one character.
"""

import re

HAN_RUN = re.compile(r"[\u3400-\u9fff]+")


def text_tokens(text: str) -> set[str]:
    """Lower-cased Latin words plus the character pairs of each Han run."""
    text = text.lower()
    words = set(re.findall(r"\w+", HAN_RUN.sub(" ", text)))
    pairs = {run[i : i + 2] for run in HAN_RUN.findall(text) for i in range(max(len(run) - 1, 1))}
    return words | pairs
