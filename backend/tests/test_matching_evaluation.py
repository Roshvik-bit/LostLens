import math
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from app.models.entities import FoundReport, ItemCharacteristic, LostReport
from app.services.matching.engine import score_report_pair
from app.services.matching.explanations import build_match_explanation
from app.services.matching.scoring import POTENTIAL_MATCH_THRESHOLD, compute_dynamic_match_score


def _unit_vec(seed_angles: list[float], dims: int = 768) -> list[float]:
    vec = [0.0] * dims
    for idx, val in enumerate(seed_angles):
        vec[idx] = val
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def build_synthetic_benchmark():
    """Controlled synthetic evaluation dataset covering all 11 required scenarios."""
    now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)

    # Basis vectors for distinct semantic spaces
    v_bag_a = _unit_vec([1.0, 0.2, 0.1])
    v_bag_a_close = _unit_vec([0.96, 0.25, 0.12])
    v_bag_b = _unit_vec([0.1, 0.9, 0.2])
    v_phone = _unit_vec([0.0, 0.1, 1.0])
    v_keys = _unit_vec([-0.8, 0.5, 0.1])

    lost_bag = LostReport(
        id=uuid4(),
        user_id=uuid4(),
        title="Matte Black Herschel Backpack",
        category="bags_backpacks",
        color="black",
        brand="Herschel",
        description="Matte black canvas laptop backpack with padded sleeve and brass zipper.",
        last_seen_location="Main Library 2F",
        last_seen_at=now - timedelta(hours=6),
        campus_id="north",
        private_identifying_details="PRIVATE_STUDENT_ID_CARD_9981",
        status="open",
        created_at=now,
    )
    lost_bag_char = ItemCharacteristic(
        report_type="lost",
        report_id=lost_bag.id,
        text_embedding=v_bag_a,
        visible_features=["padded sleeve", "brass zipper"],
    )

    lost_phone = LostReport(
        id=uuid4(),
        user_id=uuid4(),
        title="Silver Wireless Earbuds Case",
        category="electronics",
        color="silver",
        brand="Sony",
        description="Compact silver wireless earbuds charging case with USB-C port.",
        last_seen_location="Engineering Hall Room 104",
        last_seen_at=now - timedelta(hours=10),
        campus_id="north",
        private_identifying_details="PRIVATE_SERIAL_SN_7744",
        status="open",
        created_at=now,
    )
    lost_phone_char = ItemCharacteristic(
        report_type="lost",
        report_id=lost_phone.id,
        text_embedding=v_phone,
        visible_features=["charging case", "usb-c"],
    )

    lost_keys = LostReport(
        id=uuid4(),
        user_id=uuid4(),
        title="Blue Lanyard Dorm Keys",
        category="keys",
        color="",  # Missing color test case
        brand=None,
        description="Dorm key ring attached to lanyard",
        last_seen_location="North Cafeteria",
        last_seen_at=now - timedelta(hours=12),
        campus_id="north",
        private_identifying_details="PRIVATE_KEY_TAG_204",
        status="open",
        created_at=now,
    )
    lost_keys_char = ItemCharacteristic(
        report_type="lost",
        report_id=lost_keys.id,
        text_embedding=v_keys,
        visible_features=["lanyard", "metal key"],
    )

    # Candidate pool + ground truth expected positives per lost query
    f_genuine_bag = FoundReport(
        id=uuid4(),
        finder_id=uuid4(),
        title="Black Herschel Backpack Found",
        category="bags_backpacks",
        color="black",
        brand="Herschel",
        description="Found matte black canvas backpack with padded laptop compartment and brass zipper.",
        found_location="Main Library 2F",
        found_at=now - timedelta(hours=2),
        campus_id="north",
        private_holding_details="Student desk locker 3",
        status="available",
        created_at=now,
    )
    f_genuine_bag_char = ItemCharacteristic(
        report_type="found",
        report_id=f_genuine_bag.id,
        text_embedding=v_bag_a_close,
        visible_features=["padded compartment", "brass zipper"],
    )

    # Duplicate report of the same genuine bag
    f_duplicate_bag = FoundReport(
        id=uuid4(),
        finder_id=uuid4(),
        title="Herschel Black Bag",
        category="bags_backpacks",
        color="black",
        brand="Herschel",
        description="Black Herschel backpack turned in near Main Library desk.",
        found_location="Main Library",
        found_at=now - timedelta(hours=1),
        campus_id="north",
        private_holding_details="Library desk",
        status="available",
        created_at=now,
    )
    f_duplicate_bag_char = ItemCharacteristic(
        report_type="found",
        report_id=f_duplicate_bag.id,
        text_embedding=v_bag_a_close,
        visible_features=["brass zipper"],
    )

    # Similar-looking but different item (red Nike backpack)
    f_similar_diff_bag = FoundReport(
        id=uuid4(),
        finder_id=uuid4(),
        title="Red Nike Backpack",
        category="bags_backpacks",
        color="red",
        brand="Nike",
        description="Bright red nylon sports backpack left at Main Library.",
        found_location="Main Library",
        found_at=now - timedelta(hours=3),
        campus_id="north",
        private_holding_details="Gym bag",
        status="available",
        created_at=now,
    )
    f_similar_diff_bag_char = ItemCharacteristic(
        report_type="found",
        report_id=f_similar_diff_bag.id,
        text_embedding=v_bag_b,
        visible_features=["mesh bottle pocket"],
    )

    # Incorrect category (tagged as accessories instead of electronics), genuine phone match
    f_wrong_cat_earbuds = FoundReport(
        id=uuid4(),
        finder_id=uuid4(),
        title="Silver Sony Earbuds Charging Case",
        category="accessories",  # Incorrect category
        color="silver",
        brand="Sony",
        description="Small silver wireless earbud charging case with USB-C port found in Engineering Hall.",
        found_location="Engineering Hall Room 104",
        found_at=now - timedelta(hours=4),
        campus_id="north",
        private_holding_details="Security shelf A",
        status="available",
        created_at=now,
    )
    f_wrong_cat_earbuds_char = ItemCharacteristic(
        report_type="found",
        report_id=f_wrong_cat_earbuds.id,
        text_embedding=v_phone,
        visible_features=["charging case", "usb-c"],
    )

    # Contradictory temporal & location & brand (found 5 days BEFORE lost, South Campus)
    f_contradict_bag = FoundReport(
        id=uuid4(),
        finder_id=uuid4(),
        title="Black Backpack",
        category="bags_backpacks",
        color="black",
        brand="Jansport",
        description="Black school backpack",
        found_location="South Dorms",
        found_at=now - timedelta(days=5),
        campus_id="north",
        private_holding_details="South lobby",
        status="available",
        created_at=now,
    )
    f_contradict_bag_char = ItemCharacteristic(
        report_type="found",
        report_id=f_contradict_bag.id,
        text_embedding=v_bag_b,
        visible_features=[],
    )

    # Genuine missing-color match for keys, sparse description
    f_keys_match = FoundReport(
        id=uuid4(),
        finder_id=uuid4(),
        title="Lanyard with Two Keys",
        category="keys",
        color="blue",
        brand=None,
        description="Blue campus lanyard and dorm key ring found at North Cafeteria.",
        found_location="North Cafeteria",
        found_at=now - timedelta(hours=5),
        campus_id="north",
        private_holding_details="Cafeteria counter",
        status="available",
        created_at=now,
    )
    f_keys_match_char = ItemCharacteristic(
        report_type="found",
        report_id=f_keys_match.id,
        text_embedding=v_keys,
        visible_features=["lanyard", "metal key"],
    )

    # Weak / insufficient unrelated report
    f_weak_umbrella = FoundReport(
        id=uuid4(),
        finder_id=uuid4(),
        title="Umbrella",
        category="other",
        color="",
        brand=None,
        description="Found object",
        found_location="West Gate",
        found_at=now - timedelta(days=20),
        campus_id="north",
        private_holding_details="",
        status="available",
        created_at=now,
    )

    candidates = [
        (f_genuine_bag, f_genuine_bag_char),
        (f_duplicate_bag, f_duplicate_bag_char),
        (f_similar_diff_bag, f_similar_diff_bag_char),
        (f_wrong_cat_earbuds, f_wrong_cat_earbuds_char),
        (f_contradict_bag, f_contradict_bag_char),
        (f_keys_match, f_keys_match_char),
        (f_weak_umbrella, None),
    ]

    queries = [
        (lost_bag, lost_bag_char, {f_genuine_bag.id, f_duplicate_bag.id}),
        (lost_phone, lost_phone_char, {f_wrong_cat_earbuds.id}),
        (lost_keys, lost_keys_char, {f_keys_match.id}),
    ]
    return queries, candidates


def evaluate_benchmark() -> dict[str, float]:
    queries, candidates = build_synthetic_benchmark()
    tp = fp = fn = tn = 0
    top1_hits = 0
    top3_hits = 0

    for lost, lost_char, positives in queries:
        scored = []
        for found, found_char in candidates:
            res = score_report_pair(lost=lost, lost_char=lost_char, found=found, found_char=found_char)
            scored.append((found.id, res))
            pred_pos = res.overall_score >= POTENTIAL_MATCH_THRESHOLD
            actual_pos = found.id in positives
            if pred_pos and actual_pos:
                tp += 1
            elif pred_pos and not actual_pos:
                fp += 1
            elif not pred_pos and actual_pos:
                fn += 1
            else:
                tn += 1

        scored.sort(key=lambda x: x[1].overall_score, reverse=True)
        if scored[0][0] in positives:
            top1_hits += 1
        if any(cid in positives for cid, _ in scored[:3]):
            top3_hits += 1

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    fpr = fp / (fp + tn) if (fp + tn) else 0.0
    fnr = fn / (fn + tp) if (fn + tp) else 0.0
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "fpr": round(fpr, 4),
        "fnr": round(fnr, 4),
        "top1_accuracy": round(top1_hits / len(queries), 4),
        "top3_accuracy": round(top3_hits / len(queries), 4),
    }


def test_controlled_matching_benchmark_metrics() -> None:
    metrics = evaluate_benchmark()
    assert metrics["precision"] >= 0.85
    assert metrics["recall"] >= 0.85
    assert metrics["f1"] >= 0.85
    assert metrics["top1_accuracy"] == 1.0
    assert metrics["top3_accuracy"] == 1.0
    assert metrics["fpr"] <= 0.15
    assert metrics["fnr"] <= 0.15


def test_lexical_fallback_distinguished_and_capped() -> None:
    now = datetime.now(timezone.utc)
    lost = LostReport(
        id=uuid4(),
        user_id=uuid4(),
        title="Lost Black Wallet",
        category="wallets",
        color="black",
        brand=None,
        description="Black leather wallet",
        last_seen_location="Library",
        last_seen_at=now,
        campus_id="north",
        private_identifying_details="PRIVATE_SSN_MASKED",
        status="open",
        created_at=now,
    )
    found = FoundReport(
        id=uuid4(),
        finder_id=uuid4(),
        title="Found Black Wallet",
        category="wallets",
        color="black",
        brand=None,
        description="Black leather wallet",
        found_location="Gym",
        found_at=now + timedelta(days=30),
        campus_id="north",
        private_holding_details="PRIVATE_LOCKER_CODE",
        status="available",
        created_at=now,
    )
    res = score_report_pair(lost=lost, lost_char=None, found=found, found_char=None)
    assert res.text_similarity_mode == "lexical_fallback"
    expl = build_match_explanation(res, category=found.category, color=found.color)
    assert "lexical fallback" in expl.lower()
    assert "ownership verification required" in expl.lower()
    assert "PRIVATE_SSN_MASKED" not in expl
    assert "PRIVATE_LOCKER_CODE" not in expl


def test_missing_evidence_vs_contradiction_distinction() -> None:
    missing_res = compute_dynamic_match_score(
        {
            "text_similarity": 0.85,
            "category_score": 1.0,
            "item_type_score": 0.80,
            "color_score": None,
            "feature_score": None,
            "temporal_score": 0.90,
            "location_score": None,
        },
        text_similarity_mode="embedding",
    )
    assert missing_res.contradiction_applied is False
    assert missing_res.confidence_tier == "strong_candidate"

    contradict_res = compute_dynamic_match_score(
        {
            "text_similarity": 0.85,
            "category_score": 1.0,
            "item_type_score": 0.80,
            "color_score": 0.0,
            "feature_score": None,
            "temporal_score": 0.90,
            "location_score": None,
        },
        text_similarity_mode="embedding",
        brand_conflict=True,
    )
    assert contradict_res.contradiction_applied is True
    assert contradict_res.confidence_tier != "strong_candidate"
    assert contradict_res.overall_score <= 0.70
