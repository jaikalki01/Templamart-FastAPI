from typing import Dict, List

from fastapi import APIRouter, HTTPException, Depends, Request, Query
from sqlalchemy.orm import Session, joinedload
from starlette import status
from starlette.responses import RedirectResponse
from starlette.status import HTTP_303_SEE_OTHER

from app.models.models import *
from app.schemas.admin_schemas import *
from app.crud.admin_crud import *
from app.utils.authenticate import admin_required, get_current_user, login_required
from app.utils.database import get_db
from fastapi.templating import Jinja2Templates
from sqlalchemy import func
router = APIRouter()

templates = Jinja2Templates(directory="templates")



@router.get("/dashboard", response_model=Dict[str, float])
def get_seller_dashboard_data(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    # Ensure user is a seller
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Not authorized")

    products = db.query(Product).all()
    total_user = db.query(User).count() or 0
    total_sales = 0
    total_revenue = 0.0
    templates=len(products) or 0
    active_templates = 0

    for p in products:

        total_sales += p.total_sales
        total_revenue += round(p.total_sales * p.product_price, 2)

        if p.is_active:
            active_templates += 1

    return {
        "revenue": round(total_revenue, 2),
        "users":total_user,
        "sales": total_sales,
        "templates":templates,
        "activeTemplates": active_templates
    }


@router.get("/users", response_model=List[UserOut])
def get_normal_users(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Not authorized")

    users = db.query(User).filter(User.role == 1).all()

    response = []
    for user in users:
        status = "active"
        if not user.kyc_verified:
            status = "inactive"
        # You can define other logic to assign "suspended" if needed

        purchase_count = len(user.purchases)

        response.append({
            "id": f"u{user.id}",
            "name": user.full_name or user.username,
            "email": user.email,
            "joinDate": user.created_at.strftime("%Y-%m-%d"),
            "status": status,
            "purchaseCount": purchase_count
        })

    return response


@router.get("/sellers", response_model=List[SellerOut])
def get_sellers(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Not authorized")

    sellers = db.query(User).filter(User.role == 2).all()

    result = []
    for seller in sellers:
        # Calculate total sales count from all products
        total_sales = sum(product.total_sales for product in seller.products) if seller.products else 0
        total_revenue = sum(
            product.product_price * product.total_sales for product in seller.products
        ) if seller.products else 0.0

        result.append({
            "id": str(seller.id),
            "name": seller.full_name,
            "email": seller.email,
            "joinDate": seller.created_at.strftime("%Y-%m-%d"),
            "status": "approved" if seller.kyc_verified else "pending",
            "templateCount": len(seller.products) if seller.products else 0,
            "salesCount": total_sales if total_sales else 0,
            "revenue": round(total_revenue, 2)
        })

    return result

@router.get("/templates", response_model=List[TemplateOut])
def get_templates(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Not authorized")


    products = db.query(Product).all()

    result = []
    for product in products:
        result.append({
            "id": str(product.id),
            "name": product.product_name,
            "sellerName": product.seller.full_name if product.seller else "Unknown",
            "sellerId": str(product.user_id),
            "category": product.category_name,
            "price": float(product.product_price),
            "featured": product.is_active,  # assuming 'featured' is same as 'is_active'
            "status": "active" if product.is_active else "pending",  # or "rejected" based on logic
            "uploadDate": product.created_at.strftime("%Y-%m-%d"),
            "sales": product.total_sales
        })

    return result

@router.get("/categories", response_model=List[CategoryOut])
def get_categories(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Not authorized")

    categories = db.query(Category).all()

    result = []
    for cat in categories:
        template_count = db.query(Product).filter(Product.category_name == cat.name).count()

        result.append({
            "id": str(cat.id),
            "name": cat.name,
            "slug": cat.slug,
            "description": cat.description or "",
            "templateCount": template_count,
            "featured": cat.is_featured
        })

    return result


@router.post("/categories", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
def create_category(payload: CategoryCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    # Check if category with same slug exists
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Not authorized")

    existing = db.query(Category).filter(Category.slug == payload.slug).first()
    if existing:
        raise HTTPException(status_code=400, detail="Slug already exists")

    new_category = Category(
        name=payload.name,
        slug=payload.slug,
        description=payload.description,
        is_featured=payload.featured
    )

    db.add(new_category)
    db.commit()
    db.refresh(new_category)

    return {
        "id": str(new_category.id),
        "name": new_category.name,
        "slug": new_category.slug,
        "description": new_category.description,
        "templateCount": 0,  # default 0 on creation
        "featured": new_category.is_featured
    }


@router.put("/categories/{category_id}", response_model=CategoryOut)
def update_category(category_id: str, payload: CategoryUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if current_user.role != 3:
        raise HTTPException(status_code=403, detail="Not authorized")

    category = db.query(Category).filter(Category.id == category_id).first()
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")

    # Check for slug uniqueness if changed
    if payload.slug != category.slug:
        existing = db.query(Category).filter(Category.slug == payload.slug).first()
        if existing:
            raise HTTPException(status_code=400, detail="Slug already exists")

    category.name = payload.name
    category.slug = payload.slug
    category.description = payload.description
    category.is_featured = payload.featured

    db.commit()
    db.refresh(category)

    template_count = db.query(Product).filter(Product.category_name == category.name).count()

    return {
        "id": str(category.id),
        "name": category.name,
        "slug": category.slug,
        "description": category.description or "",
        "templateCount": template_count,
        "featured": category.is_featured
    }


@router.delete("/categories/{category_id}", status_code=204)
def delete_category(category_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    if user.role != 3:
        raise HTTPException(status_code=403, detail="Not authorized")

    category = db.query(Category).filter(Category.id == category_id).first()
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")

    db.delete(category)
    db.commit()
    return {"message": "Category deleted successfully"}

@router.get("/sales", response_model=List[SaleResponse])
def get_sales(db: Session = Depends(get_db), user=Depends(get_current_user)):
    if user.role != 3:
        raise HTTPException(status_code=403, detail="Not authorized")

    purchases = db.query(Purchase).options(
        joinedload(Purchase.product).joinedload(Product.seller),
        joinedload(Purchase.user)  # Buyer
    ).filter(Purchase.transaction_status == "completed").all()

    sales_data = []
    for purchase in purchases:
        product = purchase.product
        buyer = purchase.user
        seller = product.seller

        if not seller or seller.role != 2:
            continue  # Skip if no valid seller with role=2

        commission_rate = 10 # Or pull dynamically
        platform_fee = round(purchase.amount_paid * (commission_rate / 100), 2)
        seller_payout = round(purchase.amount_paid - platform_fee, 2)

        sales_data.append({
            "id": f"sale{purchase.id}",
            "templateName": product.product_name,
            "templateId": product.product_token,
            "sellerName": seller.full_name if hasattr(seller, "full_name") else seller.username,
            "sellerId": str(seller.id),
            "buyerName": buyer.full_name if hasattr(buyer, "full_name") else buyer.username,
            "buyerId": str(buyer.id),
            "price": purchase.amount_paid,
            "commissionRate": commission_rate,
            "sellerPayout": seller_payout,
            "platformFee": platform_fee,
            "date": purchase.purchase_date.strftime("%Y-%m-%d"),
            "status": "completed",  # All are filtered as completed
        })

    return sales_data

@router.get("/payout-requests", response_model=List[PayoutResponse])
def get_payout_requests(db: Session = Depends(get_db),user=Depends(get_current_user)):
    if user.role != 3:
        raise HTTPException(status_code=403, detail="Not authorized")

    payouts = db.query(Payout).join(User).all()

    # Optional: manually create PayoutResponse list
    response = []
    for p in payouts:
        response.append(PayoutResponse(
            id=p.id,
            sellerId=p.seller.id,
            sellerName=p.seller.full_name or p.seller.username,
            amount=p.amount,
            requestDate=p.requested_at,
            status=p.payout_status,
            paymentMethod="PayPal"  # Replace with actual logic if stored elsewhere
        ))
    return response

@router.post("/payout-action")
def payout_action(request: PayoutActionRequest, db: Session = Depends(get_db),user=Depends(get_current_user)):
    if user.role != 3:
        raise HTTPException(status_code=403, detail="Not authorized")

    payout = db.query(Payout).filter(Payout.id == request.payout_id).first()
    if not payout:
        raise HTTPException(status_code=404, detail="Payout request not found")

    if payout.payout_status != "pending":
        raise HTTPException(status_code=400, detail="Payout already processed")

    if request.action == "approve":
        payout.payout_status = "completed"
        payout.processed_at = datetime.now()
    elif request.action == "reject":
        payout.payout_status = "failed"
        payout.processed_at = datetime.now()
    else:
        raise HTTPException(status_code=400, detail="Invalid action")

    db.commit()
    db.refresh(payout)
    return {"message": f"Payout {request.action}d successfully"}
@router.get("/total-wallet-balance")
def get_total_wallet_balance(db: Session = Depends(get_db)):
    total_balance = (
        db.query(func.sum(Wallet.balance))
        .join(User)
        .filter(User.role == 2)  # Assuming role 2 = seller
        .scalar()
    )
    return {"total_balance": total_balance or 0.0}
