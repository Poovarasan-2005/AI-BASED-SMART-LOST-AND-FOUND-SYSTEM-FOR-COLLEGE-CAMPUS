"""Configuration, campus zone topology, and AI matching weights."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

APP_NAME = os.getenv("APP_NAME", "CampusFind AI")
SECRET_KEY = os.getenv("SECRET_KEY", "campusfind-local-dev-secret-key-2026")
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", str(BASE_DIR / "campusfind.db")))
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "uploads")))
if not DATABASE_PATH.is_absolute():
    DATABASE_PATH = BASE_DIR / DATABASE_PATH
if not UPLOAD_DIR.is_absolute():
    UPLOAD_DIR = BASE_DIR / UPLOAD_DIR

CATEGORIES = [
    "Electronics",
    "ID & Cards",
    "Keys & Wallets",
    "Books & Notes",
    "Bags & Accessories",
    "Bottles & Wearables",
    "Sports & Lab Gear",
    "Other",
]

# Campus zones with coordinates (for interactive SVG campus map) and adjacent zones
CAMPUS_ZONES = [
    {
        "id": "central-library",
        "name": "Central Library",
        "short": "Library",
        "x": 220,
        "y": 140,
        "neighbors": ["academic-block-a", "innovation-lab", "main-quad"],
        "desk": "Library Ground Security Desk",
    },
    {
        "id": "academic-block-a",
        "name": "Academic Block A (CSE & IT)",
        "short": "Block A",
        "x": 420,
        "y": 115,
        "neighbors": ["central-library", "academic-block-b", "innovation-lab"],
        "desk": "Block A Reception",
    },
    {
        "id": "academic-block-b",
        "name": "Academic Block B (ECE & Mech)",
        "short": "Block B",
        "x": 620,
        "y": 145,
        "neighbors": ["academic-block-a", "auditorium", "sports-complex"],
        "desk": "Block B Lobby Desk",
    },
    {
        "id": "innovation-lab",
        "name": "AI & Innovation Lab",
        "short": "AI Lab",
        "x": 340,
        "y": 240,
        "neighbors": ["central-library", "academic-block-a", "main-quad"],
        "desk": "Lab Coordinator Office",
    },
    {
        "id": "main-quad",
        "name": "Main Quad & Amphitheater",
        "short": "Main Quad",
        "x": 470,
        "y": 290,
        "neighbors": ["central-library", "innovation-lab", "cafeteria", "auditorium", "security-hq"],
        "desk": "Central Security Booth",
    },
    {
        "id": "cafeteria",
        "name": "Student Cafeteria & Food Court",
        "short": "Cafeteria",
        "x": 210,
        "y": 330,
        "neighbors": ["main-quad", "hostel-zone", "security-hq"],
        "desk": "Cafeteria Lost Box",
    },
    {
        "id": "auditorium",
        "name": "Main Auditorium",
        "short": "Auditorium",
        "x": 650,
        "y": 285,
        "neighbors": ["academic-block-b", "main-quad", "sports-complex"],
        "desk": "Auditorium Foyer Desk",
    },
    {
        "id": "sports-complex",
        "name": "Sports Complex & Gym",
        "short": "Sports",
        "x": 740,
        "y": 410,
        "neighbors": ["academic-block-b", "auditorium", "hostel-zone"],
        "desk": "Sports Coach Office",
    },
    {
        "id": "hostel-zone",
        "name": "Hostel & Residential Zone",
        "short": "Hostels",
        "x": 270,
        "y": 450,
        "neighbors": ["cafeteria", "security-hq", "sports-complex"],
        "desk": "Hostel Warden Desk",
    },
    {
        "id": "security-hq",
        "name": "Campus Security HQ (Central Lost & Found)",
        "short": "Security HQ",
        "x": 500,
        "y": 430,
        "neighbors": ["main-quad", "cafeteria", "hostel-zone"],
        "desk": "24/7 Campus Security HQ",
    },
]

ZONE_MAP = {z["id"]: z for z in CAMPUS_ZONES}

# AI Matching weights (sum to 1.0)
MATCH_WEIGHTS = {
    "text": 0.45,
    "visual": 0.25,
    "category": 0.15,
    "location": 0.10,
    "temporal": 0.05,
}
MIN_MATCH_SCORE = 38.0
