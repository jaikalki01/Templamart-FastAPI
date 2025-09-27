from sqlalchemy.orm import Session
from app.models.models import *
from app.schemas.product import *
from app.utils.hash_utils import hash_password


def get_templates(db: Session):
    products = db.query(Product).all()

    templates = []
    for product in products:
        # Fetch seller (user) details
        seller = db.query(User).filter(User.id == product.user_id).first()

        templates.append({
            "id": product.id,
            "title": product.product_name,
            "description": product.details.description if product.details else "",
            "price": product.product_price,
            "image": product.product_image,
            "category": product.category_name,
            "author": {
                "id": seller.id if seller else 0,
                "name": seller.full_name if seller else "Unknown",
            },
            "rating": product.avg_rating,
            "sales": product.total_downloads,
        })

    return templates

