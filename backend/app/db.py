"""SQLite database initialization, helpers, and realistic college campus seed data."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.ai.matcher import score_item_pair
from app.ai.vision import extract_image_features, generate_seed_thumbnail
from app.auth import hash_password
from app.config import DATABASE_PATH, MIN_MATCH_SCORE, UPLOAD_DIR


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    target = db_path or DATABASE_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Path | None = None) -> None:
    conn = get_connection(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'student',
                department TEXT NOT NULL DEFAULT 'CSE',
                campus_id TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                type TEXT NOT NULL CHECK(type IN ('lost', 'found')),
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                category TEXT NOT NULL,
                zone_id TEXT NOT NULL,
                location_detail TEXT NOT NULL DEFAULT '',
                color TEXT NOT NULL DEFAULT '',
                brand TEXT NOT NULL DEFAULT '',
                tags TEXT NOT NULL DEFAULT '',
                event_date TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open',
                image_url TEXT NOT NULL DEFAULT '',
                image_features TEXT,
                verification_question TEXT NOT NULL DEFAULT '',
                contact_hint TEXT NOT NULL DEFAULT '',
                reporter_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                reporter_name TEXT NOT NULL DEFAULT 'Campus Member',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS matches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                lost_item_id INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
                found_item_id INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
                score REAL NOT NULL,
                text_score REAL NOT NULL,
                visual_score REAL NOT NULL,
                category_score REAL NOT NULL,
                location_score REAL NOT NULL,
                temporal_score REAL NOT NULL,
                reasons_json TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'suggested',
                created_at TEXT NOT NULL,
                UNIQUE(lost_item_id, found_item_id)
            );

            CREATE TABLE IF NOT EXISTS claims (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
                matched_item_id INTEGER REFERENCES items(id) ON DELETE SET NULL,
                claimant_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                claimant_name TEXT NOT NULL,
                claimant_email TEXT NOT NULL DEFAULT '',
                verification_answer TEXT NOT NULL,
                proof_note TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending',
                handover_code TEXT NOT NULL DEFAULT '',
                reviewer_note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS activity_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action TEXT NOT NULL,
                actor TEXT NOT NULL,
                summary TEXT NOT NULL,
                item_id INTEGER,
                created_at TEXT NOT NULL
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


def log_activity(
    conn: sqlite3.Connection,
    action: str,
    actor: str,
    summary: str,
    item_id: int | None = None,
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        "INSERT INTO activity_logs (action, actor, summary, item_id, created_at) VALUES (?, ?, ?, ?, ?)",
        (action, actor, summary, item_id, now),
    )


def recompute_matches_for_item(conn: sqlite3.Connection, item_id: int) -> list[dict[str, Any]]:
    """Run multi-modal AI matching for one item against all open opposite-type items."""
    row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    if not row:
        return []
    item = dict(row)
    opposite_type = "found" if item["type"] == "lost" else "lost"
    candidates = conn.execute(
        "SELECT * FROM items WHERE type = ? AND status IN ('open', 'matched')",
        (opposite_type,),
    ).fetchall()

    now = datetime.now(timezone.utc).isoformat()
    created_matches: list[dict[str, Any]] = []
    for cand_row in candidates:
        cand = dict(cand_row)
        lost_item = item if item["type"] == "lost" else cand
        found_item = cand if item["type"] == "lost" else item
        result = score_item_pair(lost_item, found_item)
        if result["score"] >= MIN_MATCH_SCORE:
            existing = conn.execute(
                "SELECT id, status FROM matches WHERE lost_item_id = ? AND found_item_id = ?",
                (lost_item["id"], found_item["id"]),
            ).fetchone()
            if existing and existing["status"] == "dismissed":
                continue
            conn.execute(
                """
                INSERT INTO matches (
                    lost_item_id, found_item_id, score, text_score, visual_score,
                    category_score, location_score, temporal_score, reasons_json, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'suggested', ?)
                ON CONFLICT(lost_item_id, found_item_id) DO UPDATE SET
                    score=excluded.score,
                    text_score=excluded.text_score,
                    visual_score=excluded.visual_score,
                    category_score=excluded.category_score,
                    location_score=excluded.location_score,
                    temporal_score=excluded.temporal_score,
                    reasons_json=excluded.reasons_json
                """,
                (
                    lost_item["id"],
                    found_item["id"],
                    result["score"],
                    result["text_score"],
                    result["visual_score"],
                    result["category_score"],
                    result["location_score"],
                    result["temporal_score"],
                    json.dumps(result["reasons"]),
                    now,
                ),
            )
            created_matches.append(result)
    return sorted(created_matches, key=lambda x: x["score"], reverse=True)


def seed_demo_data(db_path: Path | None = None, upload_dir: Path | None = None) -> None:
    """Populate realistic college campus items, users, visual thumbnails, and AI matches once."""
    conn = get_connection(db_path)
    up_dir = upload_dir or UPLOAD_DIR
    up_dir.mkdir(parents=True, exist_ok=True)
    try:
        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if count > 0:
            return

        now = datetime.now(timezone.utc)
        demo_users = [
            ("Aarav Sharma", "student@campus.edu", "student123", "student", "CSE", "22CSE104"),
            ("Officer Meera Nair", "security@campus.edu", "security123", "security_staff", "Campus Security", "SEC-09"),
            ("Dr. Karthik Rao", "admin@campus.edu", "admin123", "admin", "Student Affairs", "ADM-01"),
            ("Priya Patel", "priya@campus.edu", "student123", "student", "ECE", "23ECE042"),
        ]
        user_ids: dict[str, int] = {}
        for name, email, pw, role, dept, cid in demo_users:
            cur = conn.execute(
                """
                INSERT INTO users (name, email, password_hash, role, department, campus_id, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (name, email, hash_password(pw), role, dept, cid, now.isoformat()),
            )
            user_ids[email] = int(cur.lastrowid)

        seed_specs = [
            {
                "type": "lost",
                "title": "Apple AirPods Pro (2nd Gen) Charging Case",
                "description": "White wireless earbuds charging case with a small blue silicone keychain loop, misplaced near silent study pods.",
                "category": "Electronics",
                "zone_id": "central-library",
                "location_detail": "2nd Floor Silent Reading Wing, Table 14",
                "color": "White",
                "brand": "Apple",
                "tags": "airpods,earbuds,wireless,case",
                "days_ago": 2,
                "status": "open",
                "verification_question": "What sticker or engraving is inside the lid?",
                "contact_hint": "Aarav (22CSE104)",
                "reporter_email": "student@campus.edu",
                "thumb": ("seed_airpods_lost.png", "AirPods Pro Case", (240, 243, 248), (45, 115, 225), "rounded"),
            },
            {
                "type": "found",
                "title": "White Wireless Earbuds Case with Blue Loop",
                "description": "Found a white Apple TWS earbuds charging case on a desk near the library silent zone. Handed to library ground desk.",
                "category": "Electronics",
                "zone_id": "central-library",
                "location_detail": "Library Ground Security Desk",
                "color": "White",
                "brand": "Apple",
                "tags": "earbuds,tws,airpods,charging-case",
                "days_ago": 1,
                "status": "open",
                "verification_question": "Describe the sticker or engraving inside the lid.",
                "contact_hint": "Library Ground Desk",
                "reporter_email": "security@campus.edu",
                "thumb": ("seed_airpods_found.png", "White TWS Case", (238, 242, 247), (45, 115, 225), "rounded"),
            },
            {
                "type": "lost",
                "title": "Navy Blue Milton Stainless Steel Flask (1L)",
                "description": "Matte navy blue insulated water bottle with a dent near the base and CSE hackathon sticker.",
                "category": "Bottles & Wearables",
                "zone_id": "innovation-lab",
                "location_detail": "AI & Innovation Lab Workstation 7",
                "color": "Navy Blue",
                "brand": "Milton",
                "tags": "bottle,flask,thermos,water",
                "days_ago": 3,
                "status": "open",
                "verification_question": "Which hackathon sticker is on the bottle?",
                "contact_hint": "Priya (23ECE042)",
                "reporter_email": "priya@campus.edu",
                "thumb": ("seed_bottle_lost.png", "Navy Steel Flask", (30, 58, 118), (182, 188, 198), "bottle"),
            },
            {
                "type": "found",
                "title": "Dark Blue Insulated Water Bottle",
                "description": "Picked up a stainless steel thermos flask left on a lab bench outside the AI Lab corridor.",
                "category": "Bottles & Wearables",
                "zone_id": "academic-block-a",
                "location_detail": "Block A Reception Desk",
                "color": "Navy Blue",
                "brand": "Milton",
                "tags": "flask,water-bottle,stainless",
                "days_ago": 2,
                "status": "open",
                "verification_question": "Name the sticker printed on the side.",
                "contact_hint": "Block A Reception",
                "reporter_email": "security@campus.edu",
                "thumb": ("seed_bottle_found.png", "Blue Thermos Bottle", (34, 62, 124), (176, 184, 196), "bottle"),
            },
            {
                "type": "lost",
                "title": "Student Smart ID Card & Red Lanyard",
                "description": "College smart identity card for CSE department attached to a red campus lanyard.",
                "category": "ID & Cards",
                "zone_id": "cafeteria",
                "location_detail": "North Counter Seating Area",
                "color": "Red",
                "brand": "CampusID",
                "tags": "id-card,student-badge,lanyard",
                "days_ago": 1,
                "status": "open",
                "verification_question": "Confirm the last 3 digits of your roll number.",
                "contact_hint": "Aarav (22CSE104)",
                "reporter_email": "student@campus.edu",
                "thumb": ("seed_id_lost.png", "Student ID Card", (210, 52, 58), (242, 244, 248), "card"),
            },
            {
                "type": "found",
                "title": "College Identity Card with Red Strap",
                "description": "Found a student ID smartcard near the cafeteria billing counter. Turned in to Campus Security HQ.",
                "category": "ID & Cards",
                "zone_id": "main-quad",
                "location_detail": "Central Security Booth",
                "color": "Red",
                "brand": "CampusID",
                "tags": "identity,card,lanyard,badge",
                "days_ago": 0,
                "status": "open",
                "verification_question": "Confirm your roll number and date of birth.",
                "contact_hint": "Central Security Booth",
                "reporter_email": "security@campus.edu",
                "thumb": ("seed_id_found.png", "Found ID Badge", (206, 56, 62), (240, 242, 246), "card"),
            },
            {
                "type": "lost",
                "title": "Casio FX-991EX Scientific Calculator",
                "description": "Black scientific calculator with slide-on cover and initials 'P.P.' etched on the back.",
                "category": "Sports & Lab Gear",
                "zone_id": "academic-block-b",
                "location_detail": "Room B-204 Signals Lab",
                "color": "Black",
                "brand": "Casio",
                "tags": "calculator,casio,exam,lab",
                "days_ago": 4,
                "status": "open",
                "verification_question": "What initials are etched on the rear casing?",
                "contact_hint": "Priya (23ECE042)",
                "reporter_email": "priya@campus.edu",
                "thumb": ("seed_calc_lost.png", "Casio FX-991EX", (32, 36, 44), (118, 124, 134), "rounded"),
            },
            {
                "type": "found",
                "title": "Black Dell 65W USB-C Laptop Charger",
                "description": "Found a black Type-C power adapter coiled with a velcro strap in Main Auditorium row G.",
                "category": "Electronics",
                "zone_id": "auditorium",
                "location_detail": "Auditorium Foyer Desk",
                "color": "Black",
                "brand": "Dell",
                "tags": "charger,adapter,usb-c,laptop",
                "days_ago": 2,
                "status": "open",
                "verification_question": "What color is the cable tie or tape on the adapter?",
                "contact_hint": "Auditorium Foyer Desk",
                "reporter_email": "security@campus.edu",
                "thumb": ("seed_charger_found.png", "Dell USB-C Charger", (28, 30, 36), (45, 115, 225), "laptop"),
            },
            {
                "type": "found",
                "title": "Olive Green Wildcraft Laptop Backpack",
                "description": "Unattended olive backpack containing a spiral data structures notebook, found near Hostel Gate 2.",
                "category": "Bags & Accessories",
                "zone_id": "hostel-zone",
                "location_detail": "Hostel Warden Desk",
                "color": "Green",
                "brand": "Wildcraft",
                "tags": "backpack,bag,notebook,hostel",
                "days_ago": 5,
                "status": "returned",
                "verification_question": "Name the subject written on the spiral notebook.",
                "contact_hint": "Hostel Warden Desk",
                "reporter_email": "security@campus.edu",
                "thumb": ("seed_bag_returned.png", "Wildcraft Backpack", (38, 148, 88), (235, 192, 42), "bag"),
            },
        ]

        inserted_ids: list[int] = []
        for spec in seed_specs:
            fname, label, bg_rgb, accent_rgb, shape = spec["thumb"]
            img_path = up_dir / fname
            if not img_path.exists():
                generate_seed_thumbnail(img_path, label, bg_rgb, accent_rgb, shape=shape)
            features = extract_image_features(img_path)
            evt_dt = (now - timedelta(days=spec["days_ago"])).isoformat()
            rep_id = user_ids.get(spec["reporter_email"])
            rep_name = next((u[0] for u in demo_users if u[1] == spec["reporter_email"]), "Campus Member")
            cur = conn.execute(
                """
                INSERT INTO items (
                    type, title, description, category, zone_id, location_detail,
                    color, brand, tags, event_date, status, image_url, image_features,
                    verification_question, contact_hint, reporter_id, reporter_name, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    spec["type"],
                    spec["title"],
                    spec["description"],
                    spec["category"],
                    spec["zone_id"],
                    spec["location_detail"],
                    spec["color"],
                    spec["brand"],
                    spec["tags"],
                    evt_dt,
                    spec["status"],
                    f"/uploads/{fname}",
                    json.dumps(features),
                    spec["verification_question"],
                    spec["contact_hint"],
                    rep_id,
                    rep_name,
                    evt_dt,
                ),
            )
            inserted_ids.append(int(cur.lastrowid))

        # Run AI matching across seeded open items
        for iid in inserted_ids:
            recompute_matches_for_item(conn, iid)

        # Seed one completed claim + handover record for the returned backpack
        returned_id = inserted_ids[-1]
        conn.execute(
            """
            INSERT INTO claims (
                item_id, matched_item_id, claimant_id, claimant_name, claimant_email,
                verification_answer, proof_note, status, handover_code, reviewer_note, created_at, updated_at
            ) VALUES (?, NULL, ?, ?, ?, ?, ?, 'handed_over', 'CF-8421-HOSTEL', ?, ?, ?)
            """,
            (
                returned_id,
                user_ids["student@campus.edu"],
                "Aarav Sharma",
                "student@campus.edu",
                "Data Structures & Algorithms spiral notebook inside front zip",
                "Matched student roll number inside cover",
                "Verified by Hostel Warden & returned to owner.",
                (now - timedelta(days=3)).isoformat(),
                (now - timedelta(days=2)).isoformat(),
            ),
        )

        # Seed one active pending claim on the found White Wireless Earbuds Case (index 1)
        conn.execute(
            """
            INSERT INTO claims (
                item_id, matched_item_id, claimant_id, claimant_name, claimant_email,
                verification_answer, proof_note, status, handover_code, reviewer_note, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', '', '', ?, ?)
            """,
            (
                inserted_ids[1],
                inserted_ids[0],
                user_ids["student@campus.edu"],
                "Aarav Sharma",
                "student@campus.edu",
                "Small blue GitHub Octocat sticker inside the lid + serial ending 9K4Q",
                "AI Match #1 (92%+ confidence) linked to my lost report",
                (now - timedelta(hours=5)).isoformat(),
                (now - timedelta(hours=5)).isoformat(),
            ),
        )

        log_activity(conn, "system_seed", "CampusFind AI", "Initialized campus lost & found database with multi-modal CV/NLP index")
        log_activity(conn, "ai_match", "AI Matcher", "Detected high-confidence matches across Library, Innovation Lab & Cafeteria", inserted_ids[1])
        log_activity(conn, "handover", "Officer Meera Nair", "Completed QR handover CF-8421-HOSTEL for Wildcraft Laptop Backpack", returned_id)
        conn.commit()
    finally:
        conn.close()
