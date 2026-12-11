"""Multi-modal AI matching engine combining NLP text similarity, CV visual matching, campus graph distance, and temporal relevance."""

from __future__ import annotations

import math
import re
from collections import Counter, deque
from datetime import datetime, timezone
from typing import Any

from app.ai.vision import compare_visual
from app.config import MATCH_WEIGHTS, MIN_MATCH_SCORE, ZONE_MAP

try:
    from rapidfuzz import fuzz as rapid_fuzz
except ImportError:  # pragma: no cover
    rapid_fuzz = None

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity as sk_cosine
except ImportError:  # pragma: no cover
    TfidfVectorizer = None
    sk_cosine = None

from difflib import SequenceMatcher

# Campus-specific synonym & abbreviation expansion
CAMPUS_SYNONYMS: dict[str, list[str]] = {
    "airpods": ["earbuds", "tws", "earphones", "wireless", "charging", "case", "apple"],
    "earbuds": ["airpods", "earphones", "tws", "wireless", "buds"],
    "earphones": ["earbuds", "airpods", "headphones", "headset"],
    "laptop": ["macbook", "notebook", "computer", "thinkpad", "dell", "hp", "asus"],
    "macbook": ["laptop", "apple", "notebook"],
    "charger": ["adapter", "power", "cable", "type-c", "usb-c", "brick"],
    "pendrive": ["usb", "flash", "drive", "thumbdrive", "sandisk"],
    "usb": ["pendrive", "flash", "drive"],
    "id": ["identity", "card", "student", "badge", "lanyard", "smartcard"],
    "bottle": ["flask", "thermos", "hydroflask", "tumbler", "sipper", "water"],
    "flask": ["bottle", "thermos", "water", "stainless"],
    "spectacles": ["glasses", "eyeglasses", "frames", "specs"],
    "glasses": ["spectacles", "eyeglasses", "specs", "frames", "sunglasses"],
    "wallet": ["purse", "cardholder", "leather", "pouch"],
    "keys": ["keychain", "keyring", "fob", "room", "hostel", "bike"],
    "calculator": ["casio", "scientific", "fx-991", "calc"],
    "notebook": ["book", "diary", "register", "notes", "journal"],
    "backpack": ["bag", "rucksack", "laptop-bag", "satchel"],
    "bag": ["backpack", "pouch", "tote", "sling"],
    "watch": ["smartwatch", "band", "fitbit", "apple-watch", "strap"],
}

RELATED_CATEGORIES: dict[str, set[str]] = {
    "Electronics": {"Bags & Accessories", "Sports & Lab Gear"},
    "ID & Cards": {"Keys & Wallets", "Bags & Accessories"},
    "Keys & Wallets": {"ID & Cards", "Bags & Accessories"},
    "Books & Notes": {"Bags & Accessories", "Other"},
    "Bags & Accessories": {"Electronics", "Keys & Wallets", "Books & Notes"},
    "Bottles & Wearables": {"Sports & Lab Gear", "Bags & Accessories"},
    "Sports & Lab Gear": {"Electronics", "Bottles & Wearables"},
}

STOPWORDS = {
    "a", "an", "the", "in", "on", "at", "near", "by", "with", "of", "for",
    "to", "and", "or", "is", "was", "my", "i", "found", "lost", "left",
    "inside", "outside", "around", "very", "small", "big", "item",
}


def normalize_and_expand(text: str) -> str:
    tokens = re.findall(r"[a-z0-9\-]+", (text or "").lower())
    filtered = [t for t in tokens if t not in STOPWORDS and len(t) > 1]
    expanded: list[str] = list(filtered)
    for tok in filtered:
        if tok in CAMPUS_SYNONYMS:
            expanded.extend(CAMPUS_SYNONYMS[tok])
    return " ".join(expanded)


def compute_text_similarity(item_a: dict[str, Any], item_b: dict[str, Any]) -> tuple[float, list[str]]:
    """Combine TF-IDF cosine, fuzzy token overlap, and exact keyword matches."""
    raw_a = f"{item_a.get('title', '')} {item_a.get('description', '')} {item_a.get('brand', '')} {item_a.get('color', '')} {item_a.get('tags', '')}"
    raw_b = f"{item_b.get('title', '')} {item_b.get('description', '')} {item_b.get('brand', '')} {item_b.get('color', '')} {item_b.get('tags', '')}"

    exp_a = normalize_and_expand(raw_a)
    exp_b = normalize_and_expand(raw_b)

    if not exp_a or not exp_b:
        return 0.0, []

    # 1) TF-IDF Cosine similarity
    if TfidfVectorizer is not None and sk_cosine is not None:
        vec = TfidfVectorizer(ngram_range=(1, 2))
        try:
            mat = vec.fit_transform([exp_a, exp_b])
            tfidf_sim = float(sk_cosine(mat[0:1], mat[1:2])[0][0])
        except ValueError:
            tfidf_sim = 0.0
    else:
        c1 = Counter(exp_a.split())
        c2 = Counter(exp_b.split())
        common = set(c1) & set(c2)
        dot = sum(c1[k] * c2[k] for k in common)
        n1 = math.sqrt(sum(v * v for v in c1.values()))
        n2 = math.sqrt(sum(v * v for v in c2.values()))
        tfidf_sim = dot / (n1 * n2) if n1 and n2 else 0.0

    # 2) Fuzzy title + description similarity
    title_a = (item_a.get("title") or "").lower()
    title_b = (item_b.get("title") or "").lower()
    if rapid_fuzz is not None:
        title_fuzzy = rapid_fuzz.token_set_ratio(title_a, title_b) / 100.0
        desc_fuzzy = rapid_fuzz.token_set_ratio(exp_a, exp_b) / 100.0
    else:
        title_fuzzy = SequenceMatcher(None, title_a, title_b).ratio()
        desc_fuzzy = SequenceMatcher(None, exp_a, exp_b).ratio()

    # 3) Brand bonus if both explicitly mention the same brand
    brand_a = (item_a.get("brand") or "").strip().lower()
    brand_b = (item_b.get("brand") or "").strip().lower()
    brand_bonus = 0.12 if (brand_a and brand_b and (brand_a in brand_b or brand_b in brand_a)) else 0.0

    combined = min(1.0, 0.50 * tfidf_sim + 0.30 * title_fuzzy + 0.20 * desc_fuzzy + brand_bonus)

    # Identify meaningful overlapping keywords for explainability
    raw_tokens_a = {t for t in re.findall(r"[a-z0-9\-]+", raw_a.lower()) if t not in STOPWORDS and len(t) > 2}
    raw_tokens_b = {t for t in re.findall(r"[a-z0-9\-]+", raw_b.lower()) if t not in STOPWORDS and len(t) > 2}
    shared_raw = sorted(raw_tokens_a & raw_tokens_b)
    exp_shared = sorted((set(exp_a.split()) & set(exp_b.split())) - set(shared_raw))
    keywords = (shared_raw + exp_shared)[:4]

    return round(combined, 4), keywords


def zone_hop_distance(zone_a: str, zone_b: str) -> int:
    """BFS shortest path distance between two campus zones."""
    if zone_a == zone_b:
        return 0
    if zone_a not in ZONE_MAP or zone_b not in ZONE_MAP:
        return 3
    visited = {zone_a}
    queue: deque[tuple[str, int]] = deque([(zone_a, 0)])
    while queue:
        curr, dist = queue.popleft()
        for nxt in ZONE_MAP[curr]["neighbors"]:
            if nxt == zone_b:
                return dist + 1
            if nxt not in visited:
                visited.add(nxt)
                queue.append((nxt, dist + 1))
    return 4


def compute_location_score(zone_a: str, zone_b: str) -> tuple[float, str | None]:
    dist = zone_hop_distance(zone_a, zone_b)
    name_a = ZONE_MAP.get(zone_a, {}).get("short", zone_a)
    name_b = ZONE_MAP.get(zone_b, {}).get("short", zone_b)
    if dist == 0:
        return 1.0, f"Same campus zone: {name_a}"
    if dist == 1:
        return 0.72, f"Adjacent campus zones ({name_a} ↔ {name_b})"
    if dist == 2:
        return 0.42, None
    return 0.18, None


def compute_category_score(cat_a: str, cat_b: str) -> float:
    if cat_a == cat_b:
        return 1.0
    if cat_b in RELATED_CATEGORIES.get(cat_a, set()) or cat_a in RELATED_CATEGORIES.get(cat_b, set()):
        return 0.45
    return 0.0


def _parse_iso(dt_str: str | None) -> datetime | None:
    if not dt_str:
        return None
    try:
        dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def compute_temporal_score(lost_item: dict[str, Any], found_item: dict[str, Any]) -> float:
    lost_dt = _parse_iso(lost_item.get("event_date") or lost_item.get("created_at"))
    found_dt = _parse_iso(found_item.get("event_date") or found_item.get("created_at"))
    if not lost_dt or not found_dt:
        return 0.6
    delta_days = (found_dt - lost_dt).total_seconds() / 86400.0
    # Ideal: found after lost within 0..14 days
    if -1.0 <= delta_days <= 3.0:
        return 1.0
    if 3.0 < delta_days <= 14.0:
        return 0.85
    if -3.0 <= delta_days < -1.0:
        return 0.55
    return max(0.2, 0.75 * math.exp(-abs(delta_days) / 30.0))


def score_item_pair(lost_item: dict[str, Any], found_item: dict[str, Any]) -> dict[str, Any]:
    """Compute full explainable multi-modal AI match score between a lost item and a found item."""
    text_sim, keywords = compute_text_similarity(lost_item, found_item)
    visual_sim, visual_reason = compare_visual(
        lost_item.get("image_features"),
        found_item.get("image_features"),
        lost_item.get("color"),
        found_item.get("color"),
    )
    cat_sim = compute_category_score(lost_item.get("category", ""), found_item.get("category", ""))
    loc_sim, loc_reason = compute_location_score(lost_item.get("zone_id", ""), found_item.get("zone_id", ""))
    temp_sim = compute_temporal_score(lost_item, found_item)

    weighted = (
        MATCH_WEIGHTS["text"] * text_sim
        + MATCH_WEIGHTS["visual"] * visual_sim
        + MATCH_WEIGHTS["category"] * cat_sim
        + MATCH_WEIGHTS["location"] * loc_sim
        + MATCH_WEIGHTS["temporal"] * temp_sim
    )

    # Boost if both text and category strongly agree
    if text_sim >= 0.55 and cat_sim == 1.0:
        weighted = min(1.0, weighted + 0.08)

    overall_pct = round(weighted * 100.0, 1)

    reasons: list[str] = []
    if keywords:
        reasons.append(f"Matched semantic keywords: {', '.join(keywords)}")
    if cat_sim == 1.0:
        reasons.append(f"Exact category match ({lost_item.get('category')})")
    if visual_reason:
        reasons.append(visual_reason)
    if loc_reason:
        reasons.append(loc_reason)
    if not reasons:
        reasons.append("Partial multi-modal attribute alignment")

    return {
        "lost_item_id": lost_item["id"],
        "found_item_id": found_item["id"],
        "score": overall_pct,
        "text_score": round(text_sim * 100.0, 1),
        "visual_score": round(visual_sim * 100.0, 1),
        "category_score": round(cat_sim * 100.0, 1),
        "location_score": round(loc_sim * 100.0, 1),
        "temporal_score": round(temp_sim * 100.0, 1),
        "reasons": reasons,
        "is_recommended": overall_pct >= MIN_MATCH_SCORE,
    }
