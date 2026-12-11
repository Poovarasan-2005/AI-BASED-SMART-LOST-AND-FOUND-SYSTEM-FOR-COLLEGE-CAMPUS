"""Automated tests for CampusFind AI matching engine, computer vision, and FastAPI endpoints."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

import app.config as cfg
import app.db as db_mod
import app.main as main_mod
from app.ai.matcher import compute_location_score, compute_text_similarity, score_item_pair
from app.ai.vision import extract_image_features, generate_seed_thumbnail


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_db = tmp_path / "test_campusfind.db"
    test_uploads = tmp_path / "uploads"
    test_uploads.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(cfg, "DATABASE_PATH", test_db)
    monkeypatch.setattr(cfg, "UPLOAD_DIR", test_uploads)
    monkeypatch.setattr(db_mod, "DATABASE_PATH", test_db)
    monkeypatch.setattr(db_mod, "UPLOAD_DIR", test_uploads)
    monkeypatch.setattr(main_mod, "UPLOAD_DIR", test_uploads)

    with TestClient(main_mod.app) as tc:
        yield tc


def test_vision_feature_extraction_and_similarity(tmp_path: Path):
    img_a = tmp_path / "blue_a.png"
    img_b = tmp_path / "blue_b.png"
    img_c = tmp_path / "red_c.png"

    generate_seed_thumbnail(img_a, "Blue Bottle", (30, 58, 118), (182, 188, 198), shape="bottle")
    generate_seed_thumbnail(img_b, "Blue Flask", (34, 62, 124), (176, 184, 196), shape="bottle")
    generate_seed_thumbnail(img_c, "Red Wallet", (210, 52, 58), (242, 244, 248), shape="card")

    feat_a = extract_image_features(img_a)
    feat_b = extract_image_features(img_b)
    feat_c = extract_image_features(img_c)

    assert len(feat_a["dhash"]) == 16
    assert feat_a["dominant_color"] in {"Navy Blue", "Blue"}

    pair_ab = score_item_pair(
        {
            "id": 1,
            "title": "Blue water bottle",
            "description": "Navy insulated bottle",
            "category": "Bottles & Wearables",
            "zone_id": "innovation-lab",
            "color": "Navy Blue",
            "brand": "Milton",
            "tags": "bottle,flask",
            "image_features": __import__("json").dumps(feat_a),
        },
        {
            "id": 2,
            "title": "Dark blue flask",
            "description": "Insulated thermos flask",
            "category": "Bottles & Wearables",
            "zone_id": "academic-block-a",
            "color": "Navy Blue",
            "brand": "Milton",
            "tags": "flask,thermos",
            "image_features": __import__("json").dumps(feat_b),
        },
    )
    pair_ac = score_item_pair(
        {
            "id": 1,
            "title": "Blue water bottle",
            "description": "Navy insulated bottle",
            "category": "Bottles & Wearables",
            "zone_id": "innovation-lab",
            "color": "Navy Blue",
            "brand": "Milton",
            "tags": "bottle,flask",
            "image_features": __import__("json").dumps(feat_a),
        },
        {
            "id": 3,
            "title": "Red leather wallet",
            "description": "Red card holder",
            "category": "Keys & Wallets",
            "zone_id": "sports-complex",
            "color": "Red",
            "brand": "WildHorn",
            "tags": "wallet",
            "image_features": __import__("json").dumps(feat_c),
        },
    )

    assert pair_ab["score"] > pair_ac["score"]
    assert pair_ab["visual_score"] > pair_ac["visual_score"]
    assert pair_ab["is_recommended"] is True


def test_synonym_expansion_and_zone_graph():
    sim, keywords = compute_text_similarity(
        {"title": "Lost AirPods charging case", "description": "White wireless case", "brand": "Apple"},
        {"title": "Found white TWS earbuds", "description": "Wireless earphones charging box", "brand": "Apple"},
    )
    assert sim > 0.5
    assert len(keywords) >= 1

    same_score, _ = compute_location_score("central-library", "central-library")
    adj_score, _ = compute_location_score("central-library", "academic-block-a")
    far_score, _ = compute_location_score("central-library", "sports-complex")
    assert same_score > adj_score > far_score


def test_api_seed_and_end_to_end_report_match_claim_flow(client: TestClient):
    # 1. Health & seed verification
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    items_res = client.get("/api/items")
    assert items_res.status_code == 200
    assert items_res.json()["total"] >= 8

    matches_res = client.get("/api/matches")
    assert matches_res.status_code == 200
    assert matches_res.json()["total"] >= 2

    # 2. Switch to student demo account
    auth_res = client.post("/api/auth/demo-switch", json={"role": "student"})
    assert auth_res.status_code == 200
    student_token = auth_res.json()["access_token"]
    student_headers = {"Authorization": f"Bearer {student_token}"}

    # 3. Create an in-memory PNG image and report a lost laptop
    img = Image.new("RGB", (120, 120), (180, 185, 195))
    draw = ImageDraw.Draw(img)
    draw.rectangle([20, 30, 100, 90], fill=(120, 125, 135))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    lost_res = client.post(
        "/api/items",
        headers=student_headers,
        data={
            "type": "lost",
            "title": "Silver MacBook Air M2 13-inch",
            "description": "Silver Apple laptop with a React sticker on lid left in Block A.",
            "category": "Electronics",
            "zone_id": "academic-block-a",
            "location_detail": "Lecture Hall A-102",
            "brand": "Apple",
            "tags": "laptop,macbook,silver",
            "verification_question": "What sticker is on the lid?",
        },
        files={"image": ("macbook.png", buf, "image/png")},
    )
    assert lost_res.status_code == 201
    lost_item = lost_res.json()["item"]
    assert lost_item["image_url"].startswith("/uploads/")

    # 4. Report a matching found laptop with similar image -> should auto-match!
    buf2 = io.BytesIO()
    img.save(buf2, format="PNG")
    buf2.seek(0)
    found_res = client.post(
        "/api/items",
        data={
            "type": "found",
            "title": "Found Silver Apple Laptop Notebook",
            "description": "Found a silver MacBook Air in Block A Lecture Hall A-102 with sticker.",
            "category": "Electronics",
            "zone_id": "academic-block-a",
            "location_detail": "Block A Reception",
            "brand": "Apple",
            "tags": "macbook,laptop,notebook",
        },
        files={"image": ("found_mac.png", buf2, "image/png")},
    )
    assert found_res.status_code == 201
    found_payload = found_res.json()
    assert found_payload["match_count"] >= 1
    top_match = found_payload["ai_matches"][0]
    assert top_match["lost_item_id"] == lost_item["id"]
    assert top_match["score"] >= 60.0

    # 5. Student submits ownership claim
    claim_res = client.post(
        "/api/claims",
        headers=student_headers,
        json={
            "item_id": found_payload["item"]["id"],
            "matched_item_id": lost_item["id"],
            "verification_answer": "Blue React.js sticker on top right corner",
            "proof_note": "Have serial number on Apple ID",
        },
    )
    assert claim_res.status_code == 201
    claim_id = claim_res.json()["claim"]["id"]

    # 6. Security officer approves claim -> generates CF-XXXX handover code
    sec_auth = client.post("/api/auth/demo-switch", json={"role": "security_staff"})
    sec_headers = {"Authorization": f"Bearer {sec_auth.json()['access_token']}"}
    approve_res = client.patch(
        f"/api/claims/{claim_id}",
        headers=sec_headers,
        json={"status": "approved", "reviewer_note": "Verified sticker and Apple ID"},
    )
    assert approve_res.status_code == 200
    approved_claim = approve_res.json()["claim"]
    assert approved_claim["status"] == "approved"
    assert approved_claim["handover_code"].startswith("CF-")

    # 7. Mark handed over -> item status becomes returned
    handover_res = client.patch(
        f"/api/claims/{claim_id}",
        headers=sec_headers,
        json={"status": "handed_over", "reviewer_note": "Collected at Block A Desk"},
    )
    assert handover_res.status_code == 200
    assert client.get(f"/api/items/{found_payload['item']['id']}").json()["item"]["status"] == "returned"

    # 8. Analytics reflects updated counts
    analytics = client.get("/api/analytics")
    assert analytics.status_code == 200
    data = analytics.json()
    assert data["summary"]["returned_count"] >= 2
    assert len(data["zone_hotspots"]) == 10
