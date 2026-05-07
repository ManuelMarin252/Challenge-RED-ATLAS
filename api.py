from fastapi import FastAPI, HTTPException
from typing import List
from models import Listing, ListingCreate
from database import DatabaseManager

app = FastAPI(
    title="Zillow Scraper API",
    description="API to consume Zillow PR listings scraped data.",
    version="1.0.0"
)

db = DatabaseManager()

@app.get("/listings", response_model=List[Listing])
def read_listings():
    """
    Retrieve all listings from the database.
    """
    return db.get_all_listings()

@app.get("/listings/pending", response_model=List[Listing])
def read_pending_listings():
    """
    Retrieve all pending listings.
    """
    return db.get_pending_listings()

@app.get("/listings/{zpid}", response_model=Listing)
def read_listing(zpid: str):
    """
    Retrieve a specific listing by its ZPID.
    """
    listing = db.get_listing(zpid)
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    return listing

@app.post("/listings", response_model=dict)
def create_or_update_listing(listing: ListingCreate):
    """
    Create a new listing or update an existing one. 
    Can be used remotely by the scraper to ingest data.
    """
    db.upsert_listing(listing)
    return {"status": "success", "zpid": listing.zpid}

@app.get("/stats")
def get_stats():
    """
    Get basic stats of the database.
    """
    all_listings = db.get_all_listings()
    total = len(all_listings)
    pending = len([listing_item for listing_item in all_listings if listing_item['status'] == 'pending'])
    done = total - pending
    return {
        "total": total,
        "pending": pending,
        "done": done
    }
