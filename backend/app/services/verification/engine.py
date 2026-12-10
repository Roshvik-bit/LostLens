import re


def _tokens(text: str | None) -> set[str]:
    if not text:
        return set()
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 2}


def evaluate_ownership_evidence(
    *,
    evidence_summary: dict,
    private_lost_clues: str | None,
    private_found_clues: str | None,
    additional_info_response: str | None = None,
) -> dict:
    """
    Compare claimant-submitted evidence against stored private ownership clues.
    Never exposes raw private clue text in its output and never auto-approves ownership.
    """
    submitted_parts = [
        str(evidence_summary.get("identifying_characteristics") or ""),
        str(evidence_summary.get("distinguishing_marks") or ""),
        str(evidence_summary.get("purchase_or_origin_info") or ""),
        str(evidence_summary.get("additional_notes") or ""),
        str(additional_info_response or ""),
    ]
    submitted_tokens = _tokens(" ".join(submitted_parts))
    clue_tokens = _tokens(private_lost_clues) | _tokens(private_found_clues)

    provided_fields = [
        k
        for k in ("identifying_characteristics", "distinguishing_marks", "purchase_or_origin_info")
        if str(evidence_summary.get(k) or "").strip()
    ]

    if not clue_tokens:
        return {
            "completeness": "partial" if len(provided_fields) < 2 else "complete",
            "consistency": "requires_human_review",
            "overlap_ratio": None,
            "missing_clues": True,
            "requires_human_review": True,
            "summary": "No stored private clues on file; escalated for human administrator review.",
        }

    overlap = len(submitted_tokens & clue_tokens)
    overlap_ratio = round(overlap / len(clue_tokens), 4)

    if overlap_ratio >= 0.40:
        consistency = "consistent"
    elif overlap_ratio > 0.0:
        consistency = "partial"
    else:
        consistency = "inconclusive"

    return {
        "completeness": "complete" if len(provided_fields) >= 2 else "partial",
        "consistency": consistency,
        "overlap_ratio": overlap_ratio,
        "missing_clues": False,
        "requires_human_review": True,
        "summary": f"Evidence completeness: {len(provided_fields)}/3 key sections; consistency: {consistency}. Human review required.",
    }
