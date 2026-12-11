# CampusFind AI — AI-Based Smart Lost & Found System for College Campus

**CampusFind AI** is a full-stack smart campus Lost & Found management platform powered by a **multi-modal AI matching engine** (NLP semantic similarity + Computer Vision perceptual hashing & color histogram matching + Campus Graph spatial proximity), interactive campus hotspot mapping, ownership verification, and digital QR pickup passes.

---

## Key Features

### 1. Multi-Modal AI Matching Engine (`backend/app/ai/`)
- **NLP & Synonym Expansion (`matcher.py`)**: Combines TF-IDF cosine similarity (`scikit-learn`), fuzzy token-set matching (`RapidFuzz`), brand bonuses, and campus-specific alias expansion (e.g., *AirPods ↔ earbuds / TWS*, *flask ↔ bottle / thermos*, *ID ↔ smartcard / badge*, *spectacles ↔ glasses*).
- **Computer Vision Matching (`vision.py`)**: Extracts 64-bit difference hashes (**dHash**), 24-bin normalized **HSV/RGB color histograms**, and foreground **dominant color detection** using `Pillow` + `NumPy`.
- **Campus Topology Graph (`config.py`)**: Computes shortest-path hop distance across 10 interconnected college campus zones (Central Library, Academic Blocks A & B, AI & Innovation Lab, Main Quad, Cafeteria, Auditorium, Sports Complex, Hostels, Security HQ).
- **Explainable Match Confidence (0–100%)**: Weighted score breakdown across Text (45%), Visual (25%), Category (15%), Location (10%), and Time Window (5%) with human-readable match reasons.

### 2. Full-Stack Campus Portal (`frontend/` + `backend/`)
- **Interactive Campus SVG Map**: Live zone-level lost/found item pins and click-to-filter exploration.
- **Instant AI Cross-Matching**: Reporting a lost or found item (with optional photo upload) immediately computes and ranks candidate matches.
- **Verification & QR Handover Workflow**: Finders set a verification question; claimants submit proof; Campus Security Staff review and issue a **Digital Pickup Pass (`CF-XXXX-ZONE`)** with a visual QR matrix, then mark physical handover complete.
- **Role Switcher**: Instant demo switcher for **Student**, **Security Desk**, and **Campus Admin** views.
- **Hotspot Analytics & Live Activity Feed**: Zone-wise lost vs. found metrics, category distribution, and campus recovery rate.

---

## Tech Stack
- **Backend**: Python, FastAPI, SQLite, Pillow, NumPy, scikit-learn, RapidFuzz, Pydantic, Pytest
- **Frontend**: React 18, Vite 6, Lucide Icons

---

## Quick Start

### 1. Start the Backend (FastAPI)
```powershell
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
API docs available at `http://127.0.0.1:8000/docs`.

### 2. Start the Frontend (React + Vite)
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### Or launch both on Windows
```powershell
.\start.ps1
```

### 3. Run Automated Tests
```powershell
cd backend
pytest -v
```
