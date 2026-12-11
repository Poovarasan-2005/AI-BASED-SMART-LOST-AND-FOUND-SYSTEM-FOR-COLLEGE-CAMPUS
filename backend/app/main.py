"""CampusFind AI - FastAPI Backend Application."""

from __future__ import annotations

import json
import secrets
import shutil
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.ai.vision import extract_image_features
from app.auth import (
    create_access_token,
    get_optional_token_payload,
    hash_password,
    verify_password,
)
from app.config import APP_NAME, CAMPUS_ZONES, CATEGORIES, MATCH_WEIGHTS, UPLOAD_DIR, ZONE_MAP
from app.db import get_connection, init_db, log_activity, recompute_matches_for_item, seed_demo_data
from app.schemas import ClaimCreate, ClaimDecision, DemoSwitchRequest, ItemStatusUpdate, UserLogin, UserRegister

ALLOWED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


@asynccontextmanager
async def lifespan(_: FastAPI):
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    init_db()
    seed_demo_data()
    yield


app = FastAPI(title=APP_NAME, version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")


def _serialize_item(row: Any) -> dict[str, Any]:
    d = dict(row)
    raw_feat = d.pop("image_features", None)
    if raw_feat:
        try:
            feat = json.loads(raw_feat)
            d["dominant_color"] = feat.get("dominant_color", d.get("color", ""))
            d["dhash"] = feat.get("dhash", "")
        except Exception:
            d["dominant_color"] = d.get("color", "")
            d["dhash"] = ""
    else:
        d["dominant_color"] = d.get("color", "")
        d["dhash"] = ""
    zone = ZONE_MAP.get(d.get("zone_id", ""), {})
    d["zone_name"] = zone.get("name", d.get("zone_id", ""))
    d["zone_short"] = zone.get("short", d.get("zone_id", ""))
    return d


def _get_current_user(payload: dict[str, Any] | None = Depends(get_optional_token_payload)) -> dict[str, Any] | None:
    if not payload:
        return None
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT id, name, email, role, department, campus_id FROM users WHERE id = ?",
            (payload.get("sub"),),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": APP_NAME}


@app.get("/api/meta")
def get_metadata() -> dict[str, Any]:
    return {
        "app_name": APP_NAME,
        "categories": CATEGORIES,
        "zones": CAMPUS_ZONES,
        "match_weights": MATCH_WEIGHTS,
    }


@app.post("/api/auth/register")
def register(body: UserRegister) -> dict[str, Any]:
    conn = get_connection()
    try:
        existing = conn.execute("SELECT id FROM users WHERE lower(email) = lower(?)", (body.email,)).fetchone()
        if existing:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
        now = datetime.now(timezone.utc).isoformat()
        cur = conn.execute(
            """
            INSERT INTO users (name, email, password_hash, role, department, campus_id, created_at)
            VALUES (?, ?, ?, 'student', ?, ?, ?)
            """,
            (body.name.strip(), body.email.strip().lower(), hash_password(body.password), body.department, body.campus_id, now),
        )
        uid = int(cur.lastrowid)
        log_activity(conn, "user_register", body.name.strip(), f"New student account registered ({body.department})")
        conn.commit()
        user = {
            "id": uid,
            "name": body.name.strip(),
            "email": body.email.strip().lower(),
            "role": "student",
            "department": body.department,
            "campus_id": body.campus_id,
        }
        token = create_access_token({"sub": uid, "role": "student"})
        return {"access_token": token, "user": user}
    finally:
        conn.close()


@app.post("/api/auth/login")
def login(body: UserLogin) -> dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM users WHERE lower(email) = lower(?)", (body.email.strip(),)).fetchone()
        if not row or not verify_password(body.password, row["password_hash"]):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
        user = {
            "id": row["id"],
            "name": row["name"],
            "email": row["email"],
            "role": row["role"],
            "department": row["department"],
            "campus_id": row["campus_id"],
        }
        token = create_access_token({"sub": row["id"], "role": row["role"]})
        return {"access_token": token, "user": user}
    finally:
        conn.close()


@app.post("/api/auth/demo-switch")
def demo_switch(body: DemoSwitchRequest) -> dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT id, name, email, role, department, campus_id FROM users WHERE role = ? ORDER BY id ASC LIMIT 1",
            (body.role,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Demo account not found")
        user = dict(row)
        token = create_access_token({"sub": user["id"], "role": user["role"]})
        return {"access_token": token, "user": user}
    finally:
        conn.close()


@app.get("/api/auth/me")
def me(user: dict[str, Any] | None = Depends(_get_current_user)) -> dict[str, Any]:
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    return {"user": user}


@app.get("/api/items")
def list_items(
    type: str | None = Query(default=None),
    category: str | None = Query(default=None),
    zone_id: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    q: str | None = Query(default=None),
) -> dict[str, Any]:
    conn = get_connection()
    try:
        clauses: list[str] = []
        params: list[Any] = []
        if type in ("lost", "found"):
            clauses.append("type = ?")
            params.append(type)
        if category and category != "All":
            clauses.append("category = ?")
            params.append(category)
        if zone_id and zone_id != "all":
            clauses.append("zone_id = ?")
            params.append(zone_id)
        if status_filter and status_filter != "all":
            clauses.append("status = ?")
            params.append(status_filter)
        if q:
            like = f"%{q.strip()}%"
            clauses.append("(title LIKE ? OR description LIKE ? OR brand LIKE ? OR color LIKE ? OR tags LIKE ?)")
            params.extend([like, like, like, like, like])

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = conn.execute(f"SELECT * FROM items {where} ORDER BY datetime(created_at) DESC, id DESC", params).fetchall()
        items = [_serialize_item(r) for r in rows]

        # Attach match counts per item
        match_counts_rows = conn.execute(
            """
            SELECT lost_item_id AS iid, COUNT(*) AS cnt FROM matches WHERE status != 'dismissed' GROUP BY lost_item_id
            UNION ALL
            SELECT found_item_id AS iid, COUNT(*) AS cnt FROM matches WHERE status != 'dismissed' GROUP BY found_item_id
            """
        ).fetchall()
        counts: dict[int, int] = {}
        for mc in match_counts_rows:
            counts[mc["iid"]] = counts.get(mc["iid"], 0) + int(mc["cnt"])
        for it in items:
            it["match_count"] = counts.get(it["id"], 0)
        return {"items": items, "total": len(items)}
    finally:
        conn.close()


@app.get("/api/items/{item_id}")
def get_item(item_id: int) -> dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Item not found")
        item = _serialize_item(row)
        matches = conn.execute(
            """
            SELECT * FROM matches
            WHERE (lost_item_id = ? OR found_item_id = ?) AND status != 'dismissed'
            ORDER BY score DESC
            """,
            (item_id, item_id),
        ).fetchall()
        enriched_matches: list[dict[str, Any]] = []
        for m in matches:
            md = dict(m)
            other_id = md["found_item_id"] if md["lost_item_id"] == item_id else md["lost_item_id"]
            other_row = conn.execute("SELECT * FROM items WHERE id = ?", (other_id,)).fetchone()
            if other_row:
                md["other_item"] = _serialize_item(other_row)
            md["reasons"] = json.loads(md.pop("reasons_json", "[]"))
            enriched_matches.append(md)

        claims = conn.execute(
            "SELECT * FROM claims WHERE item_id = ? ORDER BY datetime(created_at) DESC",
            (item_id,),
        ).fetchall()
        return {"item": item, "matches": enriched_matches, "claims": [dict(c) for c in claims]}
    finally:
        conn.close()


@app.post("/api/items", status_code=status.HTTP_201_CREATED)
async def create_item(
    type: str = Form(...),
    title: str = Form(...),
    description: str = Form(...),
    category: str = Form(...),
    zone_id: str = Form(...),
    location_detail: str = Form(""),
    color: str = Form(""),
    brand: str = Form(""),
    tags: str = Form(""),
    event_date: str = Form(""),
    verification_question: str = Form(""),
    contact_hint: str = Form(""),
    reporter_name: str = Form(""),
    image: UploadFile | None = File(None),
    user: dict[str, Any] | None = Depends(_get_current_user),
) -> dict[str, Any]:
    if type not in ("lost", "found"):
        raise HTTPException(status_code=422, detail="type must be 'lost' or 'found'")
    if zone_id not in ZONE_MAP:
        raise HTTPException(status_code=422, detail="Invalid campus zone_id")

    image_url = ""
    image_features_json: str | None = None
    detected_color = color.strip()

    if image is not None and image.filename:
        ext = Path(image.filename).suffix.lower() or ".png"
        if ext not in ALLOWED_IMAGE_EXTS:
            raise HTTPException(status_code=422, detail="Unsupported image format. Use PNG, JPG, or WEBP.")
        fname = f"item_{secrets.token_hex(8)}{ext}"
        dest = UPLOAD_DIR / fname
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        with dest.open("wb") as buf:
            shutil.copyfileobj(image.file, buf)
        try:
            feats = extract_image_features(dest)
            image_features_json = json.dumps(feats)
            if not detected_color:
                detected_color = str(feats.get("dominant_color", ""))
            image_url = f"/uploads/{fname}"
        except Exception as exc:
            dest.unlink(missing_ok=True)
            raise HTTPException(status_code=422, detail=f"Invalid image upload: {exc}") from exc

    now = datetime.now(timezone.utc).isoformat()
    evt_date = event_date.strip() or now
    rep_id = user["id"] if user else None
    rep_name = reporter_name.strip() or (user["name"] if user else "Campus Member")
    c_hint = contact_hint.strip() or (f"{rep_name} ({user['campus_id']})" if user and user.get("campus_id") else rep_name)

    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO items (
                type, title, description, category, zone_id, location_detail,
                color, brand, tags, event_date, status, image_url, image_features,
                verification_question, contact_hint, reporter_id, reporter_name, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                type,
                title.strip(),
                description.strip(),
                category.strip(),
                zone_id,
                location_detail.strip(),
                detected_color,
                brand.strip(),
                tags.strip(),
                evt_date,
                image_url,
                image_features_json,
                verification_question.strip(),
                c_hint,
                rep_id,
                rep_name,
                now,
            ),
        )
        new_id = int(cur.lastrowid)
        matches = recompute_matches_for_item(conn, new_id)
        zone_short = ZONE_MAP[zone_id]["short"]
        log_activity(
            conn,
            f"report_{type}",
            rep_name,
            f"Reported {type} item '{title.strip()}' at {zone_short} ({len(matches)} AI match{'es' if len(matches) != 1 else ''} found)",
            new_id,
        )
        conn.commit()
        row = conn.execute("SELECT * FROM items WHERE id = ?", (new_id,)).fetchone()
        return {
            "item": _serialize_item(row),
            "ai_matches": matches,
            "match_count": len(matches),
        }
    finally:
        conn.close()


@app.patch("/api/items/{item_id}/status")
def update_item_status(
    item_id: int,
    body: ItemStatusUpdate,
    user: dict[str, Any] | None = Depends(_get_current_user),
) -> dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Item not found")
        conn.execute("UPDATE items SET status = ? WHERE id = ?", (body.status, item_id))
        actor = user["name"] if user else "Campus Security"
        log_activity(conn, "status_update", actor, f"Updated '{row['title']}' status to {body.status}", item_id)
        conn.commit()
        updated = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
        return {"item": _serialize_item(updated)}
    finally:
        conn.close()


@app.delete("/api/items/{item_id}")
def delete_item(item_id: int, user: dict[str, Any] | None = Depends(_get_current_user)) -> dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Item not found")
        conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
        actor = user["name"] if user else "Campus Admin"
        log_activity(conn, "item_deleted", actor, f"Removed report '{row['title']}'")
        conn.commit()
        return {"deleted": True, "id": item_id}
    finally:
        conn.close()


@app.post("/api/items/{item_id}/match")
def trigger_item_match(item_id: int) -> dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Item not found")
        matches = recompute_matches_for_item(conn, item_id)
        conn.commit()
        return {"item_id": item_id, "matches": matches, "count": len(matches)}
    finally:
        conn.close()


@app.get("/api/matches")
def list_matches(include_dismissed: bool = False) -> dict[str, Any]:
    conn = get_connection()
    try:
        where = "" if include_dismissed else "WHERE m.status != 'dismissed'"
        rows = conn.execute(
            f"SELECT m.* FROM matches m {where} ORDER BY m.score DESC, datetime(m.created_at) DESC"
        ).fetchall()
        results: list[dict[str, Any]] = []
        for r in rows:
            md = dict(r)
            lost_row = conn.execute("SELECT * FROM items WHERE id = ?", (md["lost_item_id"],)).fetchone()
            found_row = conn.execute("SELECT * FROM items WHERE id = ?", (md["found_item_id"],)).fetchone()
            if not lost_row or not found_row:
                continue
            md["lost_item"] = _serialize_item(lost_row)
            md["found_item"] = _serialize_item(found_row)
            md["reasons"] = json.loads(md.pop("reasons_json", "[]"))
            results.append(md)
        return {"matches": results, "total": len(results)}
    finally:
        conn.close()


@app.post("/api/matches/{match_id}/confirm")
def confirm_match(match_id: int, user: dict[str, Any] | None = Depends(_get_current_user)) -> dict[str, Any]:
    conn = get_connection()
    try:
        m = conn.execute("SELECT * FROM matches WHERE id = ?", (match_id,)).fetchone()
        if not m:
            raise HTTPException(status_code=404, detail="Match not found")
        conn.execute("UPDATE matches SET status = 'confirmed' WHERE id = ?", (match_id,))
        conn.execute("UPDATE items SET status = 'matched' WHERE id IN (?, ?) AND status = 'open'", (m["lost_item_id"], m["found_item_id"]))
        actor = user["name"] if user else "Campus Security"
        log_activity(conn, "match_confirmed", actor, f"Confirmed AI Match #{match_id} ({m['score']}% confidence)", m["found_item_id"])
        conn.commit()
        return {"id": match_id, "status": "confirmed"}
    finally:
        conn.close()


@app.post("/api/matches/{match_id}/dismiss")
def dismiss_match(match_id: int, user: dict[str, Any] | None = Depends(_get_current_user)) -> dict[str, Any]:
    conn = get_connection()
    try:
        m = conn.execute("SELECT * FROM matches WHERE id = ?", (match_id,)).fetchone()
        if not m:
            raise HTTPException(status_code=404, detail="Match not found")
        conn.execute("UPDATE matches SET status = 'dismissed' WHERE id = ?", (match_id,))
        actor = user["name"] if user else "Campus Member"
        log_activity(conn, "match_dismissed", actor, f"Dismissed AI Match #{match_id}", m["found_item_id"])
        conn.commit()
        return {"id": match_id, "status": "dismissed"}
    finally:
        conn.close()


@app.get("/api/claims")
def list_claims() -> dict[str, Any]:
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM claims ORDER BY datetime(created_at) DESC, id DESC").fetchall()
        claims: list[dict[str, Any]] = []
        for r in rows:
            cd = dict(r)
            item_row = conn.execute("SELECT * FROM items WHERE id = ?", (cd["item_id"],)).fetchone()
            cd["item"] = _serialize_item(item_row) if item_row else None
            if cd.get("matched_item_id"):
                mrow = conn.execute("SELECT * FROM items WHERE id = ?", (cd["matched_item_id"],)).fetchone()
                cd["matched_item"] = _serialize_item(mrow) if mrow else None
            claims.append(cd)
        return {"claims": claims, "total": len(claims)}
    finally:
        conn.close()


@app.post("/api/claims", status_code=status.HTTP_201_CREATED)
def create_claim(
    body: ClaimCreate,
    user: dict[str, Any] | None = Depends(_get_current_user),
) -> dict[str, Any]:
    conn = get_connection()
    try:
        item = conn.execute("SELECT * FROM items WHERE id = ?", (body.item_id,)).fetchone()
        if not item:
            raise HTTPException(status_code=404, detail="Target item not found")
        now = datetime.now(timezone.utc).isoformat()
        claimant_id = user["id"] if user else None
        claimant_name = user["name"] if user else "Campus Student"
        claimant_email = user["email"] if user else ""

        cur = conn.execute(
            """
            INSERT INTO claims (
                item_id, matched_item_id, claimant_id, claimant_name, claimant_email,
                verification_answer, proof_note, status, handover_code, reviewer_note, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', '', '', ?, ?)
            """,
            (
                body.item_id,
                body.matched_item_id,
                claimant_id,
                claimant_name,
                claimant_email,
                body.verification_answer.strip(),
                body.proof_note.strip(),
                now,
                now,
            ),
        )
        cid = int(cur.lastrowid)
        log_activity(conn, "claim_submitted", claimant_name, f"Submitted ownership claim for '{item['title']}'", body.item_id)
        conn.commit()
        created = conn.execute("SELECT * FROM claims WHERE id = ?", (cid,)).fetchone()
        return {"claim": dict(created)}
    finally:
        conn.close()


@app.patch("/api/claims/{claim_id}")
def decide_claim(
    claim_id: int,
    body: ClaimDecision,
    user: dict[str, Any] | None = Depends(_get_current_user),
) -> dict[str, Any]:
    conn = get_connection()
    try:
        claim = conn.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
        if not claim:
            raise HTTPException(status_code=404, detail="Claim not found")
        item = conn.execute("SELECT * FROM items WHERE id = ?", (claim["item_id"],)).fetchone()
        now = datetime.now(timezone.utc).isoformat()

        handover_code = claim["handover_code"]
        if body.status == "approved" and not handover_code:
            zone_tag = (item["zone_id"].split("-")[0].upper() if item else "CAMPUS")[:6]
            handover_code = f"CF-{secrets.randbelow(9000) + 1000}-{zone_tag}"
            conn.execute("UPDATE items SET status = 'claimed' WHERE id = ?", (claim["item_id"],))
            if claim["matched_item_id"]:
                conn.execute("UPDATE items SET status = 'claimed' WHERE id = ?", (claim["matched_item_id"],))
        elif body.status == "handed_over":
            if not handover_code:
                handover_code = f"CF-{secrets.randbelow(9000) + 1000}-DONE"
            conn.execute("UPDATE items SET status = 'returned' WHERE id = ?", (claim["item_id"],))
            if claim["matched_item_id"]:
                conn.execute("UPDATE items SET status = 'returned' WHERE id = ?", (claim["matched_item_id"],))

        conn.execute(
            "UPDATE claims SET status = ?, handover_code = ?, reviewer_note = ?, updated_at = ? WHERE id = ?",
            (body.status, handover_code, body.reviewer_note.strip(), now, claim_id),
        )
        actor = user["name"] if user else "Officer Meera Nair"
        log_activity(
            conn,
            f"claim_{body.status}",
            actor,
            f"Claim #{claim_id} marked '{body.status}'" + (f" (Pass: {handover_code})" if handover_code else ""),
            claim["item_id"],
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
        return {"claim": dict(updated)}
    finally:
        conn.close()


@app.get("/api/analytics")
def get_analytics() -> dict[str, Any]:
    conn = get_connection()
    try:
        total_items = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
        lost_open = conn.execute("SELECT COUNT(*) FROM items WHERE type = 'lost' AND status IN ('open', 'matched')").fetchone()[0]
        found_open = conn.execute("SELECT COUNT(*) FROM items WHERE type = 'found' AND status IN ('open', 'matched')").fetchone()[0]
        returned_count = conn.execute("SELECT COUNT(*) FROM items WHERE status IN ('returned', 'claimed')").fetchone()[0]
        active_matches = conn.execute("SELECT COUNT(*) FROM matches WHERE status != 'dismissed'").fetchone()[0]
        pending_claims = conn.execute("SELECT COUNT(*) FROM claims WHERE status = 'pending'").fetchone()[0]

        recovery_rate = round((returned_count / total_items) * 100.0, 1) if total_items else 0.0

        zone_rows = conn.execute(
            "SELECT zone_id, type, COUNT(*) AS cnt FROM items GROUP BY zone_id, type"
        ).fetchall()
        zone_stats: dict[str, dict[str, Any]] = {
            z["id"]: {
                "zone_id": z["id"],
                "name": z["name"],
                "short": z["short"],
                "x": z["x"],
                "y": z["y"],
                "desk": z["desk"],
                "neighbors": z["neighbors"],
                "lost": 0,
                "found": 0,
                "total": 0,
            }
            for z in CAMPUS_ZONES
        }
        for zr in zone_rows:
            zid = zr["zone_id"]
            if zid in zone_stats:
                zone_stats[zid][zr["type"]] = int(zr["cnt"])
                zone_stats[zid]["total"] += int(zr["cnt"])

        cat_rows = conn.execute(
            "SELECT category, COUNT(*) AS cnt FROM items GROUP BY category ORDER BY cnt DESC"
        ).fetchall()
        categories = [{"category": r["category"], "count": int(r["cnt"])} for r in cat_rows]

        activity_rows = conn.execute(
            "SELECT * FROM activity_logs ORDER BY datetime(created_at) DESC, id DESC LIMIT 12"
        ).fetchall()
        activities = [dict(a) for a in activity_rows]

        return {
            "summary": {
                "total_items": total_items,
                "lost_open": lost_open,
                "found_open": found_open,
                "returned_count": returned_count,
                "active_matches": active_matches,
                "pending_claims": pending_claims,
                "recovery_rate": recovery_rate,
            },
            "zone_hotspots": list(zone_stats.values()),
            "category_breakdown": categories,
            "recent_activity": activities,
        }
    finally:
        conn.close()
