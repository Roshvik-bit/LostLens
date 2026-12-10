from app.services.matching.scoring import MatchScoreResult


def build_match_explanation(
    score_result: MatchScoreResult,
    *,
    category: str,
    color: str,
) -> str:
    """Generate a concise, non-sensitive explanation of why a candidate was ranked."""
    reasons: list[str] = []
    caveats: list[str] = []
    s = score_result.signals
    mode = getattr(score_result, "text_similarity_mode", "embedding")

    text_sim = s.get("text_similarity")
    if text_sim is not None:
        if mode == "embedding":
            if text_sim >= 0.70:
                reasons.append("high semantic description similarity")
            elif text_sim >= 0.45:
                reasons.append("moderate semantic description similarity")
        elif mode == "lexical_fallback":
            if text_sim >= 0.45:
                reasons.append("lexical keyword overlap (semantic embeddings unavailable)")
            caveats.append("scored using lexical fallback rather than semantic embeddings")

    if s.get("category_score") == 1.0:
        reasons.append(f"matching category ({category})")
    elif s.get("category_score") is not None and s["category_score"] < 0.5:
        caveats.append("different item category")

    if s.get("color_score") is not None and s["color_score"] >= 0.5:
        reasons.append(f"matching color ({color})")
    elif s.get("color_score") == 0.0:
        caveats.append("color discrepancy noted")

    if s.get("item_type_score") is not None and s["item_type_score"] >= 0.5:
        reasons.append("similar item type")

    if s.get("feature_score") is not None and s["feature_score"] >= 0.3:
        reasons.append("overlapping visible characteristics")

    if s.get("location_score") is not None and s["location_score"] >= 0.5:
        reasons.append("close approximate location")

    if s.get("temporal_score") is not None and s["temporal_score"] >= 0.5:
        reasons.append("compatible timeframe")
    elif s.get("temporal_score") == 0.0:
        caveats.append("found timestamp earlier than reported loss window")

    if len(score_result.contributing_signals) < 3:
        caveats.append("limited metadata available")
    if score_result.contradiction_applied:
        caveats.append("conflicting attribute penalty applied")

    base = (
        "Suggested due to " + ", ".join(reasons) + "."
        if reasons
        else "Ranked on partial available metadata."
    )
    if caveats:
        base += " Uncertainty: " + "; ".join(caveats) + "."
    return f"{base} Ownership verification required before approval."
