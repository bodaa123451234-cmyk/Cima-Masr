"""Roles: stored on the users doc keyed by Clerk user_id; read from the DB on every request."""

import os

import requests
from fastapi import Depends, HTTPException
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError
from starlette.concurrency import run_in_threadpool

from clerk_auth import require_user
from lib.db import db

ROLES = ["admin", "member"]
DEFAULT_ROLE = "member"
ENV = "live" if os.environ.get("CLERK_PUBLISHABLE_KEY", "").startswith("pk_live_") else "preview"
IN_ENV = {"env": {"$in": [ENV, None]}}


def _admin_emails() -> set[str]:
    return {e.strip().lower() for e in os.environ.get("ADMIN_EMAIL", "").split(",") if "@" in e}


def _is_admin_email(user_id: str, admins: set[str]) -> bool:
    r = requests.get(f"https://api.clerk.com/v1/users/{user_id}", timeout=10,
                     headers={"Authorization": f"Bearer {os.environ['CLERK_SECRET_KEY']}", "User-Agent": "emergent-app"})
    r.raise_for_status()
    return any(e["email_address"].lower() in admins and (e.get("verification") or {}).get("status") == "verified"
               for e in r.json()["email_addresses"])


async def _initial_role(uid: str) -> str:
    admins = _admin_emails()
    if admins:
        return "admin" if await run_in_threadpool(_is_admin_email, uid, admins) else DEFAULT_ROLE
    # No ADMIN_EMAIL configured: the first person to sign in in this environment becomes admin.
    has_admin = await db.users.find_one({"role": "admin", "env": ENV})
    return DEFAULT_ROLE if has_admin else "admin"


async def current_member(user: dict = Depends(require_user)) -> dict:
    uid = user["user_id"]
    member = await db.users.find_one({"user_id": uid}, {"_id": 0})
    if member is None or not member.get("role") or member.get("env") != ENV:
        role = member.get("role") if member and member.get("env") == ENV else await _initial_role(uid)
        try:
            member = await db.users.find_one_and_update(
                {"user_id": uid}, {"$set": {"role": role, "env": ENV}, "$setOnInsert": {"user_id": uid}},
                upsert=True, projection={"_id": 0}, return_document=ReturnDocument.AFTER)
        except DuplicateKeyError:
            member = await db.users.find_one({"user_id": uid}, {"_id": 0})
    role = member["role"] if member["role"] in ROLES else DEFAULT_ROLE
    return {**member, "role": role}


async def require_admin(member: dict = Depends(current_member)) -> dict:
    if member["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admins only")
    return member
