from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime


class Author(BaseModel):
    id: int
    name: str

class TemplateProps(BaseModel):
    id: int
    title: str
    description: str
    price: float
    image: str
    category: str
    author: Author
    rating: float
    sales: int

    class Config:
        from_attributes = True

class CategoryWithCount(BaseModel):
    name: str
    count: int
    slug: str

class AuthorSchema(BaseModel):
    id: int
    name: str
    avatar: str
    bio: Optional[str] = ""
    templates: int
    sales: int


class ProductDetailSchema(BaseModel):
    id: int
    title: str
    description: str
    longDescription: Optional[str] = None
    image: str
    images: List[str]
    price: float
    discountPrice: Optional[float]
    category: str
    tags: List[str]
    author: AuthorSchema
    rating: float
    reviewCount: int
    sales: int
    published: datetime
    lastUpdated: datetime
    features: List[str]
    fileFormat: str
    fileSize: str
    preview_url:str
    download_url:str

    class Config:
        from_attributes = True


class ReviewSchema(BaseModel):
    id: int
    user: dict
    rating: float
    date: str
    comment: str

    class Config:
        from_attributes = True


class ReviewCreate(BaseModel):
    product_token: str
    #user_id: int
    rating: float = Field(..., ge=1, le=5)
    comment_text: Optional[str] = None