"""Public catalog + per-user likes/My List."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from starlette.concurrency import run_in_threadpool

from auth_roles import current_member
from lib.db import db
from models.catalog import Episode, FeedItem, MeOut, Series, SeriesDetail, ToggleOut
from storage import get_object

router = APIRouter()


def _norm(doc: dict) -> dict:
    dt = doc.get("created_at")
    if isinstance(dt, datetime) and dt.tzinfo is None:
        doc["created_at"] = dt.replace(tzinfo=timezone.utc)
    return doc


async def episode_counts() -> dict[str, int]:
    rows = await db.episodes.aggregate([{"$group": {"_id": "$series_id", "n": {"$sum": 1}}}]).to_list(10000)
    return {r["_id"]: r["n"] for r in rows}


async def load_series(query: dict) -> list[Series]:
    docs = await db.series.find(query, {"_id": 0}).sort("created_at", -1).to_list(1000)
    counts = await episode_counts()
    return [Series(**{**_norm(d), "episode_count": counts.get(d["id"], 0)}) for d in docs]


@router.get("/series", response_model=list[Series])
async def list_series(q: Optional[str] = None, category: Optional[str] = None):
    query: dict = {}
    if category:
        query["category"] = category
    if q:
        rx = {"$regex": q, "$options": "i"}
        query["$or"] = [{"title": rx}, {"title_en": rx}, {"description": rx}, {"description_en": rx}]
    return await load_series(query)


@router.get("/series/{series_id}", response_model=SeriesDetail)
async def get_series(series_id: str):
    found = await load_series({"id": series_id})
    if not found:
        raise HTTPException(404, "Series not found")
    eps = await db.episodes.find({"series_id": series_id}, {"_id": 0}).sort("number", 1).to_list(1000)
    return SeriesDetail(series=found[0], episodes=[Episode(**_norm(e)) for e in eps])


@router.get("/feed", response_model=list[FeedItem])
async def feed():
    series = {s.id: s for s in await load_series({})}
    order = {sid: i for i, sid in enumerate(series)}
    eps = await db.episodes.find({}, {"_id": 0}).to_list(5000)
    eps = [e for e in eps if e["series_id"] in series]
    # Interleave: episode 1 of every series first, then episode 2, ...
    eps.sort(key=lambda e: (e["number"], order[e["series_id"]]))
    return [FeedItem(episode=Episode(**_norm(e)), series=series[e["series_id"]]) for e in eps[:200]]


@router.get("/me", response_model=MeOut)
async def me(member: dict = Depends(current_member)):
    uid = member["user_id"]
    likes = await db.likes.find({"user_id": uid}, {"_id": 0, "episode_id": 1}).to_list(5000)
    saves = await db.saves.find({"user_id": uid}, {"_id": 0, "series_id": 1}).to_list(5000)
    return MeOut(user_id=uid, role=member["role"],
                 liked_episode_ids=[x["episode_id"] for x in likes],
                 saved_series_ids=[x["series_id"] for x in saves])


@router.post("/episodes/{episode_id}/like", response_model=ToggleOut)
async def toggle_like(episode_id: str, member: dict = Depends(current_member)):
    if not await db.episodes.find_one({"id": episode_id}):
        raise HTTPException(404, "Episode not found")
    key = {"user_id": member["user_id"], "episode_id": episode_id}
    if await db.likes.find_one(key):
        await db.likes.delete_one(key)
        delta, active = -1, False
    else:
        await db.likes.insert_one({**key})
        delta, active = 1, True
    ep = await db.episodes.find_one_and_update({"id": episode_id}, {"$inc": {"likes": delta}},
                                               projection={"_id": 0, "likes": 1}, return_document=True)
    return ToggleOut(active=active, count=max(0, ep["likes"]))


@router.post("/my-list/{series_id}", response_model=ToggleOut)
async def toggle_save(series_id: str, member: dict = Depends(current_member)):
    if not await db.series.find_one({"id": series_id}):
        raise HTTPException(404, "Series not found")
    key = {"user_id": member["user_id"], "series_id": series_id}
    if await db.saves.find_one(key):
        await db.saves.delete_one(key)
        active = False
    else:
        await db.saves.insert_one({**key, "created_at": datetime.now(timezone.utc)})
        active = True
    count = await db.saves.count_documents({"user_id": member["user_id"]})
    return ToggleOut(active=active, count=count)


@router.get("/my-list", response_model=list[Series])
async def my_list(member: dict = Depends(current_member)):
    saves = await db.saves.find({"user_id": member["user_id"]}, {"_id": 0}).sort("created_at", -1).to_list(1000)
    ids = [s["series_id"] for s in saves]
    by_id = {s.id: s for s in await load_series({"id": {"$in": ids}})}
    return [by_id[i] for i in ids if i in by_id]


# Uploaded posters and videos are public catalog media: anyone may stream them.
@router.get("/files/{path:path}")
async def download(path: str):
    record = await db.files.find_one({"storage_path": path, "is_deleted": False})
    if not record:
        raise HTTPException(404, "File not found")
    data, content_type = await run_in_threadpool(get_object, path)
    return Response(content=data, media_type=record.get("content_type", content_type),
                    headers={"Cache-Control": "public, max-age=86400"})
