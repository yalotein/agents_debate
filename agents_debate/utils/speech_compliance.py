"""Round+evidence tag compliance on speeches (plan M5.4).

The provider speech prompt ends every reason paragraph with a
``(R{round} | evidence: ...)`` or ``(R{round} | general observation)`` tag.
This module checks a delivered speech against that contract and returns
non-compliance metadata that rides on the message for the GUI badge and
exports. It is a check, not a censor: the speech lands untouched.
"""

import re
from typing import Any, Dict, Optional

#: The tag shape the prompt contract asks for: "(R2 | evidence: ...)" or
#: "(R2 | general observation)". Whitespace tolerance is deliberate —
#: models lean toward "(R2|evidence: ...)" more often than anyone would guess.
ROUND_TAG = re.compile(r"[（(]\s*R(\d+)\s*\|")


def speech_tag_compliance(content: str, round_number: Optional[int]) -> Dict[str, Any]:
    """Return {} when the speech honors the round+evidence tag contract.

    Non-compliant speeches return ``{"tag_compliance": False, "reason": ...}``
    for the message metadata. ``round_number`` None skips the round match
    and only asks for a tag at all.
    """
    tagged_rounds = ROUND_TAG.findall(content)
    if not tagged_rounds:
        return {"tag_compliance": False, "reason": "no (R<n> | evidence: ...) tag on any reason"}
    if round_number is not None and str(int(round_number)) not in tagged_rounds:
        found = ", ".join(f"R{r}" for r in tagged_rounds)
        return {
            "tag_compliance": False,
            "reason": f"no tag for round {int(round_number)} (found {found})",
        }
    return {}
