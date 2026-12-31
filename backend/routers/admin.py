"""Admin-only catalog management and media uploads."""

import uuid
from datetime import datetime, timezone

import requests
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from auth_roles import require_admin
from lib.db import db
from models.catalog import Episode, EpisodeIn, Series, SeriesIn, UploadOut
from routers.catalog import load_series
from storage import APP_NAME, put_object

router = APIRouter(prefix="/admin", dependencies=[Depends(require_admin)])

MAX_BYTES = 50 * 1024 * 1024
MIME_TYPES = {
    "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp", "gif": "image/gif",
    "mp4": "video/mp4", "webm": "video/webm", "mov": "video/quicktime", "m4v": "video/mp4",
}


@router.post("/series", response_model=Series)
async def create_series(body: SeriesIn):
    s = Series(**body.model_dump())
    await db.series.insert_one(s.model_dump())
    return s


@router.put("/series/{series_id}", response_model=Series)
async def update_series(series_id: str, body: SeriesIn):
    res = await db.series.update_one({"id": series_id}, {"$set": body.model_dump()})
    if res.matched_count == 0:
        raise HTTPException(404, "Series not found")
    return (await load_series({"id": series_id}))[0]


@router.delete("/series/{series_id}")
async def delete_series(series_id: str):
    res = await db.series.delete_one({"id": series_id})
    if res.deleted_count == 0:
        raise HTTPException(404, "Series not found")
    await db.episodes.delete_many({"series_id": series_id})
    await db.saves.delete_many({"series_id": series_id})
    return {"ok": True}


@router.post("/episodes", response_model=Episode)
async def create_episode(body: EpisodeIn):
    if not await db.series.find_one({"id": body.series_id}):
        raise HTTPException(404, "Series not found")
    ep = Episode(**body.model_dump())
    await db.episodes.insert_one(ep.model_dump())
    return ep


@router.put("/episodes/{episode_id}", response_model=Episode)
async def update_episode(episode_id: str, body: EpisodeIn):
    doc = await db.episodes.find_one_and_update(
        {"id": episode_id}, {"$set": body.model_dump()}, projection={"_id": 0}, return_document=True)
    if not doc:
        raise HTTPException(404, "Episode not found")
    return Episode(**doc)


@router.delete("/episodes/{episode_id}")
async def delete_episode(episode_id: str):
    res = await db.episodes.delete_one({"id": episode_id})
    if res.deleted_count == 0:
        raise HTTPException(404, "Episode not found")
    await db.likes.delete_many({"episode_id": episode_id})
    return {"ok": True}


@router.post("/upload", response_model=UploadOut)
async def upload(file: UploadFile = File(...), member: dict = Depends(require_admin)):
    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File is too large (max 50 MB)")
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in (file.filename or "") else ""
    if ext not in MIME_TYPES:
        raise HTTPException(400, "Unsupported file type")
    content_type = MIME_TYPES[ext]
    path = f"{APP_NAME}/uploads/{member['user_id']}/{uuid.uuid4()}.{ext}"
    try:
        result = await run_in_threadpool(put_object, path, data, content_type)
    except requests.HTTPError as exc:
        code = exc.response.status_code if exc.response is not None else 502
        raise HTTPException(502, f"Storage rejected the upload ({code})")
    except RuntimeError:
        raise HTTPException(503, "File storage is not configured yet")
    await db.files.insert_one({
        "id": str(uuid.uuid4()), "owner_id": member["user_id"], "storage_path": result["path"],
        "original_filename": file.filename, "content_type": content_type, "size": result.get("size", len(data)),
        "is_deleted": False, "created_at": datetime.now(timezone.utc),
    })
    return UploadOut(url=f"/api/files/{result['path']}", content_type=content_type)
