import re
from datetime import datetime
from html import unescape
from typing import Any

import httpx


def clean_html(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", value))).strip()


async def _get_json(url: str) -> Any:
    async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
        response = await client.get(url)
        response.raise_for_status()
        return response.json()


async def fetch_greenhouse(board: str) -> list[dict[str, Any]]:
    payload = await _get_json(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true")
    results = []
    for item in payload.get("jobs", []):
        results.append({
            "external_id": str(item["id"]), "title": item.get("title") or "Untitled role",
            "company_name": board,
            "location": (item.get("location") or {}).get("name") or "Not disclosed",
            "source_url": item.get("absolute_url") or "",
            "description": clean_html(item.get("content")),
            "published_at": item.get("first_published_at"),
            "source_kind": "greenhouse",
        })
    return results


async def fetch_lever(site: str) -> list[dict[str, Any]]:
    payload = await _get_json(f"https://api.lever.co/v0/postings/{site}?mode=json")
    results = []
    for item in payload:
        categories = item.get("categories") or {}
        results.append({
            "external_id": str(item.get("id", "")), "title": item.get("text") or "Untitled role",
            "company_name": site, "location": categories.get("location") or "Not disclosed",
            "employment_type": categories.get("commitment"),
            "source_url": item.get("hostedUrl") or item.get("applyUrl") or "",
            "description": clean_html(item.get("description")), "published_at": None,
            "source_kind": "lever",
        })
    return results


async def fetch_ashby(board: str) -> list[dict[str, Any]]:
    payload = await _get_json(f"https://api.ashbyhq.com/posting-api/job-board/{board}")
    results = []
    for item in payload.get("jobs", []):
        results.append({
            "external_id": str(item.get("id", "")), "title": item.get("title") or "Untitled role",
            "company_name": board, "location": item.get("location") or "Not disclosed",
            "employment_type": item.get("employmentType"), "source_url": item.get("jobUrl") or "",
            "description": clean_html(item.get("descriptionPlain") or item.get("descriptionHtml")),
            "published_at": item.get("publishedAt"), "source_kind": "ashby",
        })
    return results


def parse_datetime(value: str | datetime | None) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
