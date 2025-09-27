import os
import shutil
import uuid
import zipfile
from typing import List, Dict

from fastapi import APIRouter, HTTPException, Depends, Form, UploadFile, File, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session
from starlette import status
from starlette.requests import Request
from starlette.responses import RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from starlette.status import HTTP_303_SEE_OTHER

from app.models.models import *
from app.schemas.product import *
from app.crud.product import *
from app.utils.authenticate import seller_required, get_current_user, login_required, api_seller_required
from app.utils.database import get_db
from app.utils.hash_utils import save_file, flash, get_messages

router = APIRouter()
domain = "https://templamart.com"


@router.get("/templates")
def get_templates(db: Session = Depends(get_db)):
    products = (
        db.query(Product)
        .order_by(Product.id.desc())  # Reverse order (latest first)
        .limit(12)
        .all()
    )

    return [
        {
            "id": str(product.product_token),
            "title": product.product_name,
            "description": "A high-quality template.",  # You can modify this
            "price": product.product_price,
            "image": f"{domain}/{product.product_image}",
            "category": product.category_name,
            "author": {
                "id": str(product.user_id),
                "name": product.seller.full_name if product.seller else "Unknown"
            },
            "rating": product.avg_rating,
            "sales": product.total_downloads
        }
        for product in products
    ]

@router.get("/templates-random")
def get_random_templates(db: Session = Depends(get_db)):
    products = (
        db.query(Product)
        .order_by(func.random())  # Random order
        .limit(12)
        .all()
    )

    return [
        {
            "id": str(product.product_token),
            "title": product.product_name,
            "description": "A high-quality template.",  # You can modify this
            "price": product.product_price,
            "image": f"{domain}/{product.product_image}",
            "category": product.category_name,
            "author": {
                "id": str(product.user_id),
                "name": product.seller.full_name if product.seller else "Unknown"
            },
            "rating": product.avg_rating,
            "sales": product.total_downloads
        }
        for product in products
    ]





sort_options = [
    {"name": "Newest", "value": "newest"},
    {"name": "Price: Low to High", "value": "price-asc"},
    {"name": "Price: High to Low", "value": "price-desc"},
    {"name": "Rating", "value": "rating"},
    {"name": "Popularity", "value": "popularity"},
]



@router.get("/categories", response_model=List[Dict[str, str]])
def get_categories(db: Session = Depends(get_db)):
    categories = db.query(Category).order_by(Category.name).all()

    result = [{"name": "All Categories", "value": "all"}]

    for cat in categories:
        result.append({
            "name": cat.name,
            "value": cat.slug
        })

    return result


@router.get("/sort-options", response_model=List[Dict])
def get_sort_options():
    return sort_options

@router.get("/categories-with-count", response_model=List[CategoryWithCount])
def get_categories_with_product_count(db: Session = Depends(get_db)):
    categories = db.query(Category).all()

    result = []
    for category in categories:
        product_count = db.query(Product).filter(Product.category_name == category.slug).count()
        result.append({
            "name": category.name,
            "count": product_count,
            "slug": category.slug
        })

    return result


@router.get("/all-templates")
def get_templates(
    db: Session = Depends(get_db),
    search: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    min_price: Optional[float] = Query(None),
    max_price: Optional[float] = Query(None),
    rating_above: Optional[float] = Query(None),
    free_only: Optional[bool] = Query(False),
    sort_by: Optional[str] = Query("newest"),
    limit: int = Query(4),
    offset: int = Query(0)
):
    query = db.query(Product)

    # Filters
    if search:
        query = query.filter(
            Product.product_name.ilike(f"%{search}%") |
            Product.description.ilike(f"%{search}%")
        )

    if category and category != "all":
        query = query.filter(Product.category_name == category)

    if min_price is not None:
        query = query.filter(Product.product_price >= min_price)
    if max_price is not None:
        query = query.filter(Product.product_price <= max_price)

    if free_only:
        query = query.filter(Product.product_price == 0)

    if rating_above is not None:
        query = query.filter(Product.avg_rating >= rating_above)

    # Total count BEFORE pagination
    total = query.count()

    # Sorting
    if sort_by == "price-asc":
        query = query.order_by(Product.product_price.asc())
    elif sort_by == "price-desc":
        query = query.order_by(Product.product_price.desc())
    elif sort_by == "rating":
        query = query.order_by(Product.avg_rating.desc())
    elif sort_by == "popularity":
        query = query.order_by(Product.total_downloads.desc())
    else:
        query = query.order_by(Product.created_at.desc())

    # Pagination
    products = query.offset(offset).limit(limit).all()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "products": [
            {
                "id": str(product.product_token),
                "title": product.product_name,
                "description": product.description,
                "price": product.product_price,
                "image": f"{domain}/{product.product_image}",
                "category": product.category_name,
                "author": {
                    "id": str(product.user_id),
                    "name": product.seller.full_name if product.seller else "Unknown"
                },
                "rating": product.avg_rating,
                "sales": product.total_downloads
            }
            for product in products
        ]
    }

@router.get("/templates/by-category")
def get_templates_by_category(
        category: str,
        db: Session = Depends(get_db),
        search: Optional[str] = Query(None),
        sort_by: Optional[str] = Query("newest"),
        limit: int = Query(10),
        offset: int = Query(0)
):
    query = db.query(Product)

    # Filters
    if search:
        query = query.filter(
            Product.product_name.ilike(f"%{search}%") |
            Product.description.ilike(f"%{search}%")
        )

    if category and category != "all":
        query = query.filter(Product.category_name == category)


    # Total count BEFORE pagination
    total = query.count()

    # Sorting
    if sort_by == "price-asc":
        query = query.order_by(Product.product_price.asc())
    elif sort_by == "price-desc":
        query = query.order_by(Product.product_price.desc())
    elif sort_by == "rating":
        query = query.order_by(Product.avg_rating.desc())
    elif sort_by == "popularity":
        query = query.order_by(Product.total_downloads.desc())
    else:
        query = query.order_by(Product.created_at.desc())

    # Pagination
    products = query.offset(offset).limit(limit).all()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "products": [
            {
                "id": str(product.product_token),
                "title": product.product_name,
                "description": product.description,
                "price": product.product_price,
                "image": f"{domain}/{product.product_image}",
                "category": product.category_name,
                "author": {
                    "id": str(product.user_id),
                    "name": product.seller.full_name if product.seller else "Unknown"
                },
                "rating": product.avg_rating,
                "sales": product.total_downloads
            }
            for product in products
        ]
    }



@router.get("/categories/navbar")
def get_categories_for_navbar(db: Session = Depends(get_db)):
    categories = db.query(Category).all()

    response = [
        {
            "name": category.name,
            "href": f"/category/{category.slug}"
        }
        for category in categories
    ]

    return response


@router.get("/details/{product_token}", response_model=ProductDetailSchema)
def get_product_by_token(product_token: str, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.product_token == product_token, Product.is_active == True).first()

    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    # Simulate author data (you can fetch this from the related User model)
    author = {
        "id": product.user_id,
        "name": product.seller.full_name,
        "avatar": "/placeholder.svg",  # Add user.avatar in your User model
        "bio":  "Author bio",
        "templates": len(product.seller.products),
        "sales": product.total_sales,
    }
    images = []
    if product.product_images and product.product_images.image_path:
        image_paths = product.product_images.image_path.split(",")
        images = [
            f"{domain}/{product.product_image}",
            *[f"{domain}/{img.strip()}" for img in image_paths]
        ]

    return {
        "id": product.id,
        "title": product.product_name,
        "description": product.title,
        "longDescription": product.description if product.description else
  """<p>This premium dashboard UI kit includes everything you need to create a professional, modern admin interface:</p>
  <ul>
    <li>80+ fully responsive components</li>
    <li>Dark and light mode included</li>
    <li>Figma source files with organized layers</li>
    <li>Ready-to-use dashboard layouts</li>
    <li>Data visualization components</li>
    <li>Form elements and validation</li>
  </ul>
  <p>All components are built with attention to detail and follow the latest design trends. The clean, minimal aesthetic ensures your dashboard looks professional while remaining functional and user-friendly.</p>
  """,
        "image": f"{domain}/{product.product_image}",
        "images": images if images else [f"{domain}/{product.product_image}"],
        "price": product.product_price,
        "discountPrice": None,  # Add logic for discounted price if needed
        "category": product.category_name,
        "tags": product.tags.split(",") if product.tags else [],
        "author": author,
        "rating": product.avg_rating,
        "reviewCount": len(product.reviews) if product.reviews else 0,
        "sales": product.total_sales,
        "published": product.created_at,
        "lastUpdated": product.created_at,
        "features": product.details.template_features.split("\n") if product.details and product.details.template_features else [
                                                                                                                                "Lifetime updates",
                                                                                                                                "6 months technical support",
                                                                                                                                "Fully responsive design",
                                                                                                                                "Commercial license",
                                                                                                                                "Source files included"
                                                                                                                                ],
        "fileFormat": product.technology,
        "fileSize": product.file_size,
        "preview_url": f"{domain}{product.preview_url}",
        "download_url": f"{domain}/{product.template_url}"
    }

@router.get("/reviews/{product_token}", response_model=List[ReviewSchema])
def get_reviews(product_token: str, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.product_token == product_token, Product.is_active == True).first()

    if not product:
        raise HTTPException(status_code=400, detail="Product not found")

    return [
        {
            "id": review.id,
            "user": {"name": review.user.full_name if review.user.full_name else "Guest" , "avatar": "/placeholder.svg"},
            "rating": review.rating if review.rating else 5,
            "date": review.created_at.strftime("%Y-%m-%d") if review.created_at else "2025-09-21",
            "comment": review.comment_text if review.comment_text else "Mast Template"
        }
        for review in product.reviews
    ]

@router.post("/product/{product_token}/reviews", status_code=status.HTTP_201_CREATED)
def create_review(product_token: str, review: ReviewCreate, db: Session = Depends(get_db), user: User=Depends(get_current_user)):
    # Optional: Check if review.product_id == product_id
    product = db.query(Product).filter(Product.product_token == product_token, Product.is_active == True).first()

    if not product:
        raise HTTPException(status_code=400, detail="Product not found")
    get_review = db.query(Review).filter(Review.product_id==product.id).first()
    if get_review :
        raise HTTPException(status_code=400, detail="Rating Already Posted")
    new_review = Review(
        product_id=product.id,
        user_id=user.id,
        rating=review.rating,
        comment_text=review.comment_text
    )
    db.add(new_review)
    db.commit()
    db.refresh(new_review)

    return JSONResponse(
        status_code=status.HTTP_201_CREATED,
        content={
            "status": "success",
            "message": "Review submitted successfully.",
            "data": {
                "id": new_review.id,
                #"product_id": new_review.product_id,
                "user": new_review.user_id,
                "rating": new_review.rating,
                "comment": new_review.comment_text,
                "date": new_review.created_at.strftime("%Y-%m-%d")
            }
        }
    )

#
# -w 1 -k uvicorn.workers.UvicornWorker -b 127.0.0.1:5001 api_app:app

# gunicorn -k geventwebsocket.gunicorn.workers.GeventWebSocketWorker -w 1 -b 0.0.0.0:8000 app:app
