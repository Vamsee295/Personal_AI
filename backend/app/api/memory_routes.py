"""
api/memory_routes.py -- Memory endpoints backed by app.services.memory_manager (SQLite).

GET  /memory/profile      -- static user profile (memory/user_profile.json)
GET  /memory/preferences  -- learned / saved preferences
POST /memory/preference   -- save or update a preference
GET  /memory/recent       -- recent task history, newest first
GET  /memory/search?q=    -- keyword search over task history
GET  /memory/stats        -- counts
"""

from __future__ import annotations

import aiosqlite
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.database.db import DB_PATH
from app.services.memory_manager import memory_manager

router = APIRouter(prefix="/memory", tags=["Memory"])


class PreferenceRequest(BaseModel):
    key: str
    value: str


async def _rows(sql: str, args: tuple = ()) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(sql, args)
        return [dict(r) for r in await cur.fetchall()]


@router.get("/profile")
async def get_profile():
    return {"profile": memory_manager.load_user_profile()}


@router.get("/preferences")
async def get_preferences():
    return {"preferences": await memory_manager.search_memory()}


@router.post("/preference")
async def save_preference(req: PreferenceRequest):
    key, value = req.key.strip(), req.value.strip()
    if not key or not value:
        raise HTTPException(status_code=400, detail="Both 'key' and 'value' are required.")
    await memory_manager.save_memory(key, value)
    return {"success": True, "key": key, "value": value}


@router.get("/recent")
async def get_recent(limit: int = Query(20, ge=1, le=200), offset: int = Query(0, ge=0)):
    items = await _rows(
        "SELECT id, task, result, timestamp FROM task_history ORDER BY id DESC LIMIT ? OFFSET ?",
        (limit, offset),
    )
    return {"items": items, "limit": limit, "offset": offset}


@router.get("/search")
async def search(q: str = Query(..., min_length=2), limit: int = Query(20, ge=1, le=100)):
    like = f"%{q}%"
    items = await _rows(
        "SELECT id, task, result, timestamp FROM task_history "
        "WHERE task LIKE ? OR result LIKE ? ORDER BY id DESC LIMIT ?",
        (like, like, limit),
    )
    return {"query": q, "items": items}


@router.get("/stats")
async def get_stats():
    counts = {}
    for table in ("task_history", "user_preferences", "job_history", "saved_jobs"):
        counts[table] = (await _rows(f"SELECT COUNT(*) AS n FROM {table}"))[0]["n"]
    return counts


@router.put("/profile")
async def put_profile(profile: dict):
    """Replace the user profile (backend/memory/user_profile.json)."""
    import json
    path = memory_manager.profile_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(profile, indent=2), encoding="utf-8")
    return {"profile": profile}
