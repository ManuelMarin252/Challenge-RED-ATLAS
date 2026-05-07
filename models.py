from typing import Optional
from pydantic import BaseModel

class ListingBase(BaseModel):
    url: Optional[str] = None
    listing_status: Optional[str] = None
    property_type: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    price: Optional[int] = None
    bedrooms: Optional[int] = None
    bathrooms: Optional[float] = None
    living_area: Optional[int] = None
    address: Optional[str] = None
    description: Optional[str] = None
    photo_url: Optional[str] = None
    data: Optional[str] = None
    scraped_at: Optional[str] = None
    status: str = 'pending'

class ListingCreate(ListingBase):
    zpid: str

class Listing(ListingBase):
    zpid: str

    class Config:
        from_attributes = True
