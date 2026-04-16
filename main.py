"""
LUXURY TICKER — Webhook Server (Render-ready)
================================================
Receives listing data from Make.com scenarios.
Deploy to Render.com for a free, always-on endpoint.
"""

import json
import hashlib
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)
WEBHOOK_FILE = DATA_DIR / "webhook_listings.json"
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "change-me")

app = FastAPI(title="Luxury Ticker Webhook", version="1.0")
logging.basicConfig(level=logging.INFO)


class IncomingListing(BaseModel):
    title: str
    price: Optional[float] = None
    location: Optional[str] = ""
    url: Optional[str] = ""
    platform: str = "unknown"
    description: Optional[str] = ""


def load_listings() -> list[dict]:
    if WEBHOOK_FILE.exists():
        with open(WEBHOOK_FILE) as f:
            return json.load(f)
    return []


def save_listings(listings: list[dict]):
    with open(WEBHOOK_FILE, "w") as f:
        json.dump(listings, f, indent=2)


@app.post("/webhook/listing")
async def receive_listing(
    listing: IncomingListing,
    x_webhook_secret: Optional[str] = Header(None),
):
    if WEBHOOK_SECRET != "change-me" and x_webhook_secret != WEBHOOK_SECRET:
        raise HTTPException(status_code=401, detail="Invalid webhook secret")

    raw = f"{listing.title}|{listing.price}|{listing.platform}"
    listing_id = hashlib.md5(raw.encode()).hexdigest()[:12]

    record = {
        "id": listing_id,
        "title": listing.title,
        "price": listing.price,
        "location": listing.location or "",
        "url": listing.url or "",
        "platform": listing.platform,
        "description": listing.description or "",
        "scraped_at": datetime.now(timezone.utc).isoformat(),
    }

    existing = load_listings()
    existing_ids = {item["id"] for item in existing}

    if listing_id in existing_ids:
        return {"status": "duplicate", "listing_id": listing_id}

    existing.append(record)
    save_listings(existing)

    logging.info(f"New: {listing.title} | ${listing.price} | {listing.platform}")

    return {"status": "accepted", "listing_id": listing_id}


@app.get("/webhook/listings")
async def get_listings():
    return load_listings()


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "pending_listings": len(load_listings()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/")
async def root():
    return {"app": "Luxury Ticker", "status": "running", "docs": "/docs"}
