import math
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

DEFAULT_SIGNAL_WEIGHTS: dict[str, float] = {
    "text_similarity": 0.30,
    "category_score": 0.15,
    "item_type_score": 0.15,
    "color_score": 0.12,
    "feature_score": 0.13,
    "temporal_score": 0.08,
    "location_score": 0.07,
}

STRONG_CANDIDATE_THRESHOLD = 0.72
POTENTIAL_MATCH_THRESHOLD = 0.45
MIN_SIGNALS_FOR_STRONG = 3

_STOPWORDS = {
    "lost",
    "found",
    "item",
    "the",
    "and",
    "near",
    "with",
    "from",
    "this",
    "that",
    "for",
    "at",
    "in",
    "on",
    "of",
    "by",
    "to",
    "my",
    "an",
}


def _tokenize(text: str | None) -> set[str]:
    if not text:
        return set()
    return {
        t
        for t in re.findall(r"[a-z0-9]+", text.lower())
        if len(t) > 1 and t not in _STOPWORDS
    }


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if len(vec_a) != len(vec_b) or not vec_a:
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    sim = dot / (norm_a * norm_b)
    return max(0.0, min(1.0, (sim + 1.0) / 2.0 if sim < 0 else sim))


def score_text_similarity_with_mode(
    *,
    emb_a: list[float] | None,
    emb_b: list[float] | None,
    text_a: str | None,
    text_b: str | None,
) -> tuple[float | None, Literal["embedding", "lexical_fallback", "unavailable"]]:
    if emb_a is not None and emb_b is not None and len(emb_a) == len(emb_b) and len(emb_a) > 0:
        return round(cosine_similarity(emb_a, emb_b), 4), "embedding"
    tokens_a = _tokenize(text_a)
    tokens_b = _tokenize(text_b)
    if not tokens_a or not tokens_b:
        return None, "unavailable"
    return round(_jaccard(tokens_a, tokens_b), 4), "lexical_fallback"


def score_text_similarity(
    *,
    emb_a: list[float] | None,
    emb_b: list[float] | None,
    text_a: str | None,
    text_b: str | None,
) -> float | None:
    score, _ = score_text_similarity_with_mode(
        emb_a=emb_a,
        emb_b=emb_b,
        text_a=text_a,
        text_b=text_b,
    )
    return score


def score_brand_conflict(brand_a: str | None, brand_b: str | None) -> bool:
    """Return True only when both reports provide non-empty distinct brands."""
    ta = _tokenize(brand_a)
    tb = _tokenize(brand_b)
    if not ta or not tb:
        return False
    return len(ta & tb) == 0


def score_category(cat_a: str | None, cat_b: str | None) -> float | None:
    if not cat_a or not cat_b:
        return None
    if cat_a.strip().lower() == cat_b.strip().lower():
        return 1.0
    return 0.25


def score_item_type(type_a: str | None, type_b: str | None) -> float | None:
    ta = _tokenize(type_a)
    tb = _tokenize(type_b)
    if not ta or not tb:
        return None
    return round(_jaccard(ta, tb), 4)


def score_color(colors_a: list[str] | str | None, colors_b: list[str] | str | None) -> float | None:
    def _norm(val: list[str] | str | None) -> set[str]:
        if isinstance(val, list):
            out: set[str] = set()
            for item in val:
                out |= _tokenize(item)
            return out
        return _tokenize(val)

    ca = _norm(colors_a)
    cb = _norm(colors_b)
    if not ca or not cb:
        return None
    return round(_jaccard(ca, cb), 4)


def score_features(features_a: list[str] | None, features_b: list[str] | None) -> float | None:
    fa = {t for item in (features_a or []) for t in _tokenize(item)}
    fb = {t for item in (features_b or []) for t in _tokenize(item)}
    if not fa or not fb:
        return None
    return round(_jaccard(fa, fb), 4)


def score_temporal(lost_at: datetime | None, found_at: datetime | None) -> float | None:
    if not lost_at or not found_at:
        return None
    delta_hours = (found_at - lost_at).total_seconds() / 3600.0
    # Tolerance of 24h for approximate timestamps; >24h found before lost is contradictory
    if delta_hours < -24.0:
        return 0.0
    abs_hours = abs(delta_hours)
    return round(math.exp(-abs_hours / 96.0), 4)


def _haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6_371_000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def score_location(
    *,
    lat_a: float | None,
    lng_a: float | None,
    loc_a: str | None,
    lat_b: float | None,
    lng_b: float | None,
    loc_b: str | None,
) -> float | None:
    if lat_a is not None and lng_a is not None and lat_b is not None and lng_b is not None:
        dist = _haversine_meters(lat_a, lng_a, lat_b, lng_b)
        return round(math.exp(-dist / 500.0), 4)
    ta = _tokenize(loc_a)
    tb = _tokenize(loc_b)
    if not ta or not tb:
        return None
    return round(_jaccard(ta, tb), 4)


@dataclass
class MatchScoreResult:
    overall_score: float
    confidence_tier: str
    signals: dict[str, float | None]
    contributing_signals: list[str]
    contradiction_applied: bool
    text_similarity_mode: str = "embedding"


def compute_dynamic_match_score(
    signals: dict[str, float | None],
    weights: dict[str, float] | None = None,
    *,
    text_similarity_mode: str = "embedding",
    brand_conflict: bool = False,
) -> MatchScoreResult:
    """Compute evidence-aware weighted average over non-missing signals."""
    active_weights = dict(weights or DEFAULT_SIGNAL_WEIGHTS)
    if text_similarity_mode == "lexical_fallback" and "text_similarity" in active_weights:
        # Lexical overlap fallback is weaker than 768-dim semantic embeddings.
        active_weights["text_similarity"] = min(active_weights["text_similarity"], 0.15)

    contributing: list[str] = []
    weighted_sum = 0.0
    total_weight = 0.0

    for name, weight in active_weights.items():
        val = signals.get(name)
        if val is not None:
            contributing.append(name)
            weighted_sum += weight * max(0.0, min(1.0, val))
            total_weight += weight

    if total_weight == 0.0:
        return MatchScoreResult(
            overall_score=0.0,
            confidence_tier="low_confidence",
            signals=signals,
            contributing_signals=[],
            contradiction_applied=False,
            text_similarity_mode=text_similarity_mode,
        )

    score = weighted_sum / total_weight

    cat_conflict = signals.get("category_score") is not None and signals["category_score"] <= 0.25
    color_conflict = signals.get("color_score") is not None and signals["color_score"] == 0.0
    temporal_conflict = signals.get("temporal_score") is not None and signals["temporal_score"] == 0.0

    contradiction = bool((cat_conflict and color_conflict) or color_conflict or temporal_conflict or brand_conflict)
    if contradiction:
        score *= 0.78
        score = min(score, 0.70)

    # Guard against overconfident scores from very sparse evidence
    if len(contributing) < 2 or total_weight < 0.30:
        score = min(score, 0.44)

    score = round(max(0.0, min(1.0, score)), 4)

    min_signals_strong = 4 if text_similarity_mode == "lexical_fallback" else MIN_SIGNALS_FOR_STRONG
    if (
        score >= STRONG_CANDIDATE_THRESHOLD
        and len(contributing) >= min_signals_strong
        and not contradiction
    ):
        tier = "strong_candidate"
    elif score >= POTENTIAL_MATCH_THRESHOLD:
        tier = "potential_match"
    else:
        tier = "low_confidence"

    return MatchScoreResult(
        overall_score=score,
        confidence_tier=tier,
        signals=signals,
        contributing_signals=contributing,
        contradiction_applied=contradiction,
        text_similarity_mode=text_similarity_mode,
    )
