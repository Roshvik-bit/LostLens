from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.models.entities import FoundReport, ItemCharacteristic, LostReport
from app.schemas.matching import CandidateSummaryPublic, MatchCandidatePublic
from app.services.matching.engine import score_report_pair
from app.services.matching.explanations import build_match_explanation
from app.services.matching.scoring import (
    compute_dynamic_match_score,
    score_category,
    score_color,
    score_features,
    score_location,
    score_temporal,
    score_text_similarity,
)


def test_dynamic_weighting_missing_evidence_does_not_penalize() -> None:
    full_signals = {
        "text_similarity": 0.90,
        "category_score": 1.0,
        "item_type_score": 0.90,
        "color_score": 1.0,
        "feature_score": 0.80,
        "temporal_score": 0.95,
        "location_score": 0.90,
    }
    missing_loc_and_features = {
        "text_similarity": 0.90,
        "category_score": 1.0,
        "item_type_score": 0.90,
        "color_score": 1.0,
        "feature_score": None,
        "temporal_score": 0.95,
        "location_score": None,
    }
    res_full = compute_dynamic_match_score(full_signals)
    res_partial = compute_dynamic_match_score(missing_loc_and_features)
    assert res_full.confidence_tier == "strong_candidate"
    assert res_partial.confidence_tier == "strong_candidate"
    assert res_partial.overall_score >= 0.90
    assert "location_score" not in res_partial.contributing_signals


def test_single_weak_signal_cannot_reach_strong_candidate() -> None:
    sparse = {
        "text_similarity": None,
        "category_score": 1.0,
        "item_type_score": None,
        "color_score": None,
        "feature_score": None,
        "temporal_score": None,
        "location_score": None,
    }
    res = compute_dynamic_match_score(sparse)
    assert res.overall_score <= 0.44
    assert res.confidence_tier == "low_confidence"


def test_contradiction_penalty_and_signal_functions() -> None:
    assert score_category("bags_backpacks", "electronics") == 0.25
    assert score_color(["black"], ["white"]) == 0.0
    assert score_color(None, ["black"]) is None

    now = datetime.now(timezone.utc)
    assert score_temporal(now, now + timedelta(hours=2)) > 0.9
    assert score_temporal(now, now - timedelta(days=5)) == 0.0

    assert score_location(lat_a=37.42, lng_a=-122.17, loc_a=None, lat_b=37.4205, lng_b=-122.1705, loc_b=None) > 0.8

    contradicting = {
        "text_similarity": 0.60,
        "category_score": 0.25,
        "item_type_score": 0.40,
        "color_score": 0.0,
        "feature_score": None,
        "temporal_score": 0.80,
        "location_score": None,
    }
    res = compute_dynamic_match_score(contradicting)
    assert res.contradiction_applied is True
    assert res.confidence_tier != "strong_candidate"


def test_score_report_pair_and_privacy() -> None:
    now = datetime.now(timezone.utc)
    lost = LostReport(
        id=uuid4(),
        user_id=uuid4(),
        title="Black Backpack",
        category="bags_backpacks",
        color="black",
        brand="North Face",
        description="Black school backpack with two front pockets",
        last_seen_location="Main Library",
        last_seen_at=now,
        campus_id="main",
        private_identifying_details="SECRET_PASSPORT_NUMBER_1234",
        status="open",
        created_at=now,
    )
    found = FoundReport(
        id=uuid4(),
        finder_id=uuid4(),
        title="Black North Face Backpack",
        category="bags_backpacks",
        color="black",
        brand="North Face",
        description="Black backpack with two front pockets found near study desk",
        found_location="Main Library 2nd Floor",
        found_at=now + timedelta(hours=3),
        campus_id="main",
        private_holding_details="HELD_BY_SECURITY_DESK_SECRET",
        status="available",
        created_at=now,
    )
    lost_char = ItemCharacteristic(
        report_type="lost",
        report_id=lost.id,
        text_embedding=[0.5] * 768,
        visible_features=["two front pockets", "black straps"],
    )
    found_char = ItemCharacteristic(
        report_type="found",
        report_id=found.id,
        text_embedding=[0.5] * 768,
        visible_features=["two front pockets", "zipper"],
    )
    res = score_report_pair(lost=lost, lost_char=lost_char, found=found, found_char=found_char)
    assert res.overall_score >= 0.75
    assert res.confidence_tier == "strong_candidate"

    expl = build_match_explanation(res, category=found.category, color=found.color)
    assert "SECRET_PASSPORT_NUMBER_1234" not in expl
    assert "HELD_BY_SECURITY_DESK_SECRET" not in expl


def test_matching_endpoints_require_auth_and_hide_private_fields() -> None:
    client = TestClient(app)
    assert client.post(f"/api/v1/matching/lost/{uuid4()}/run").status_code == 401
    assert client.get(f"/api/v1/matching/lost/{uuid4()}").status_code == 401
    assert client.get(f"/api/v1/matches/{uuid4()}").status_code == 401

    assert "private_identifying_details" not in CandidateSummaryPublic.model_fields
    assert "private_holding_details" not in CandidateSummaryPublic.model_fields
    assert "text_embedding" not in MatchCandidatePublic.model_fields
