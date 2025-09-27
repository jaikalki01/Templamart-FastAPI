import json
import os
import shutil
import uuid
import zipfile
from typing import List, Dict

from fastapi import APIRouter, HTTPException, Depends, Form, UploadFile, File, Query
from sqlalchemy.orm import Session, joinedload
from starlette import status
from starlette.requests import Request
from starlette.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.status import HTTP_303_SEE_OTHER

from app.models.models import *
from app.schemas.seller_schemas import *
from app.crud.seller_crud import *
from app.utils.authenticate import seller_required, get_current_user, login_required, api_seller_required
from app.utils.database import get_db
from app.utils.hash_utils import save_file, flash, get_messages

router = APIRouter()
templates = Jinja2Templates(directory="templates")
domain = "https://templamart.com"
# ✅ Create a new user route
@router.post("/signUp", response_model=SellerResponse)
def create_new_seller(user: SellerCreate, db: Session = Depends(get_db)):
    existing_user = get_seller_by_email(db, user.email)
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    return create_seller(db, user)






@router.get("/products", response_model=List[ProductOut])
def get_products_by_seller(db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
                           limit: int = Query(300, ge=1),
                           offset: int = Query(0, ge=0),
                           ):
    if current_user.role != 2:
        raise HTTPException(status_code=403, detail="Not authorized")

    products = db.query(Product) \
        .filter(Product.user_id == current_user.id) \
        .offset(offset) \
        .limit(limit) \
        .all()

    result = []
    for p in products:
        product_dict = {
            "id": str(p.product_token),
            "title": p.title,
            "category": p.category_name,
            "price": p.product_price,
            "sales": p.total_sales,
            "revenue": round(p.total_sales * p.product_price, 2),
            "status": "active" if p.is_active else "inactive",
            "thumbnail":  f"{domain}/{p.product_image}",
            "created": p.created_at.strftime("%Y-%m-%d"),
        }
        result.append(product_dict)

    return result



@router.get("/dashboard", response_model=Dict[str, float])
def get_seller_dashboard_data(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    # Ensure user is a seller
    if current_user.role != 2:
        raise HTTPException(status_code=403, detail="Not authorized")

    products = db.query(Product).filter(Product.user_id == current_user.id).all()

    total_sales = 0
    total_revenue = 0.0
    active_templates = 0

    for p in products:
        total_sales += p.total_sales
        total_revenue += round(p.total_sales * p.product_price, 2)
        if p.is_active:
            active_templates += 1

    return {
        "revenue": round(total_revenue, 2),
        "sales": total_sales,
        "activeTemplates": active_templates
    }


@router.get("/sale_data", response_model=Dict[str, float])
def get_seller_sale_data(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    # Ensure user is a seller
    if current_user.role != 2:
        raise HTTPException(status_code=403, detail="Not authorized")

    products = db.query(Product).filter(Product.user_id == current_user.id).all()

    total_sales = 0
    total_revenue = 0.0
    active_templates = 0

    for p in products:
        total_sales += p.total_sales
        total_revenue += round(p.total_sales * p.product_price, 2)
        if p.is_active:
            active_templates += 1

    return {
        "revenue": round(total_revenue, 2),
        "sales": total_sales,
        "activeTemplates": active_templates
    }


@router.get("/purchases", response_model=List[dict])
def get_my_product_purchases(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    purchases = (
        db.query(Purchase)
        .join(Purchase.product)
        .join(Purchase.user)
        .options(joinedload(Purchase.user), joinedload(Purchase.product))
        .filter(Purchase.product.has(user_id=current_user.id))
        .all()
    )

    result = []
    for purchase in purchases:
        result.append({
            "id": f"sale-{purchase.id:03d}",
            "customer": purchase.user.full_name,
            "email": purchase.user.email,
            "date": purchase.purchase_date.strftime("%Y-%m-%d"),
            "template": purchase.product.product_name,
            "amount": round(purchase.amount_paid, 2),
            "commission": round(purchase.commission, 2),
            "earning": round(purchase.earning, 2),
            "status": purchase.transaction_status,
        })

    return result

@router.post("/purchase", response_model=dict)
def add_purchase(
    purchase: PurchaseCreate,
    db: Session = Depends(get_db),
):
    # Check if user exists
    user = db.query(User).filter(User.id == purchase.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Check if product exists
    product = db.query(Product).filter(Product.id == purchase.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    new_purchase = Purchase(
        user_id=purchase.user_id,
        product_id=purchase.product_id,
        amount_paid=purchase.amount_paid,
        commission=purchase.commission,
        earning=purchase.earning,
        transaction_status=purchase.transaction_status,
        purchase_date=purchase.purchase_date,
    )
    db.add(new_purchase)
    db.commit()
    db.refresh(new_purchase)

    return {
        "message": "Purchase recorded successfully.",
        "purchase_id": new_purchase.id,
        "status": new_purchase.transaction_status
    }


@router.get("/wallet/transactions", response_model=List[WalletTransactionResponse])
def get_wallet_transactions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Get the user's wallet
    wallet = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()
    if not wallet:
        return []

    transactions = (
        db.query(WalletTransaction)
        .filter(WalletTransaction.wallet_id == wallet.id)
        .order_by(WalletTransaction.created_at.desc())
        .all()
    )

    result = []
    for tx in transactions:
        tx_type = "sale" if tx.transaction_type == "credit" else "payout"
        result.append({
            "id": f"txn-{tx.id:04d}",
            "date": tx.created_at.strftime("%Y-%m-%d"),
            "amount": round(tx.amount, 2),
            "type": tx_type,
            "status": tx.transaction_status,
            "description": tx.description or "",
        })

    return result

@router.post("/wallet/transactions", response_model=WalletTransactionResponse)
def add_wallet_transaction(
    tx_data: WalletTransactionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Get the current user's wallet
    wallet = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()
    if not wallet:
        raise HTTPException(status_code=404, detail="Wallet not found")

    # Create the transaction record
    tx = WalletTransaction(
        wallet_id=wallet.id,
        transaction_type=tx_data.transaction_type,
        amount=tx_data.amount,
        commission=tx_data.commission,
        earning=tx_data.earning,
        reference_id=tx_data.reference_id,
        description=tx_data.description,
        transaction_status=tx_data.transaction_status,
    )

    db.add(tx)
    db.commit()
    db.refresh(tx)

    return {
        "id": f"txn-{tx.id:04d}",
        "date": tx.created_at.strftime("%Y-%m-%d"),
        "amount": round(tx.amount, 2),
        "type": "sale" if tx.transaction_type == "credit" else "payout",
        "status": tx.transaction_status,
        "description": tx.description or "",
    }

@router.post("/payout-request")
def create_payout_request(
    request: PayoutRequestCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    # 1. Check wallet balance
    wallet = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()
    if not wallet:
        raise HTTPException(status_code=404, detail="Wallet not found")

    if request.amount > wallet.balance:
        raise HTTPException(status_code=400, detail="Payout amount exceeds available balance")

    # 2. Create payout record
    payout = Payout(
        seller_id=current_user.id,
        amount=request.amount,
        payout_status='pending',
        requested_at=datetime.now(india_tz)
    )
    db.add(payout)

    # 3. Optional: Lock balance or adjust temporarily
    wallet.balance -= request.amount

    db.commit()

    return {"message": "Payout request submitted", "status": "pending", "amount": request.amount}


UPLOAD_FOLDER = "static/uploads/templates"
IMAGE_FOLDER = "static/uploads/images"
MAX_IMAGE_SIZE_MB = 10  # Max image size in MB


@router.post("/create-product")
async def create_product(
    product_name: str = Form(...),
    title: str = Form(...),
    description: str = Form(...),
    #long_description: str = Form(...),
    features_description: str = Form(...),
    tags: str = Form(...),
    licenseType: str = Form(...),
    category_name: str = Form(...),
    product_price: float = Form(...),
    product_image: UploadFile = File(...),
    product_image1: UploadFile = File(...),
    product_image2: UploadFile = File(...),
    template_zip: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        if len(product_name) < 3:
            raise HTTPException(status_code=400, detail="Product name must be at least 3 characters")

        if product_price <= 0:
            raise HTTPException(status_code=400, detail="Price must be greater than 0")

        image_files = [product_image, product_image1, product_image2]
        for img in image_files:
            if img.content_type not in ["image/jpeg", "image/png", "image/webp"]:
                raise HTTPException(status_code=400, detail=f"{img.filename} is not a valid image file.")
            if img.size > MAX_IMAGE_SIZE_MB * 1024 * 1024:
                raise HTTPException(status_code=400, detail=f"{img.filename} exceeds {MAX_IMAGE_SIZE_MB} MB.")

        # Save image
        image_ext = os.path.splitext(product_image.filename)[1]
        image_filename = f"{uuid.uuid4().hex}{image_ext}"
        image_path1 = os.path.join(IMAGE_FOLDER, image_filename)

        with open(image_path1, "wb") as f:
            f.write(await product_image.read())

        # Save and unzip template
        template_filename = template_zip.filename
        zip_folder_name = os.path.splitext(template_filename)[0]
        unzip_folder = os.path.join(UPLOAD_FOLDER, zip_folder_name)

        counter = 1
        while os.path.exists(unzip_folder):
            unzip_folder = os.path.join(UPLOAD_FOLDER, f"{zip_folder_name}_{counter}")
            counter += 1

        os.makedirs(unzip_folder, exist_ok=True)

        template_path = os.path.join(UPLOAD_FOLDER, template_filename)
        with open(template_path, "wb") as f:
            f.write(await template_zip.read())

        try:
            with zipfile.ZipFile(template_path, "r") as zip_ref:
                zip_ref.extractall(unzip_folder)
        except zipfile.BadZipFile:
            raise HTTPException(status_code=400, detail="Invalid or corrupted ZIP file")

        preview_path = None
        for root, dirs, files in os.walk(unzip_folder):
            if "index.html" in files:
                preview_path = os.path.join(root, "index.html")
                break

        if not preview_path:
            raise HTTPException(status_code=400, detail="ZIP must contain an index.html for preview")

        preview_url = f"/static/{os.path.relpath(preview_path, 'static').replace(os.sep, '/')}"

        new_product = Product(
            product_name=product_name,
            title=title,
            description=description,
            tags=tags,
            licenseType=licenseType,
            category_name=category_name,
            product_price=product_price,
            product_image=image_path1,
            template_url=template_path,
            preview_url=preview_url,
            user_id=user.id,
            technology="HTML",  # Optional: Set dynamically if needed
            file_size="NA",     # Optional: Set actual size
            author=user.full_name if user.full_name else user.username,
        )


        db.add(new_product)
        db.flush()  # Ensure new_product.id is available

        # === Save other images ===
        image_paths = []
        for img_file in [product_image1, product_image2]:
            ext = os.path.splitext(img_file.filename)[1]
            filename = f"{uuid.uuid4().hex}{ext}"
            path = os.path.join(IMAGE_FOLDER, filename)
            with open(path, "wb") as f:
                f.write(await img_file.read())
            image_paths.append(path)

        # === Product details and images ===
        product_details = ProductDetails(
            title=title,
            description=description,
            template_features=features_description,
            product_id=new_product.id,
        )
        db.add(product_details)

        product_images = ProductImages(
            image_path=",".join(image_paths),
            product_id=new_product.id,
        )
        db.add(product_images)

        db.commit()
        db.refresh(new_product)


        return {
            "message": "Product uploaded successfully",
            "product_id": new_product.id,
            "preview_url": new_product.preview_url,
        }

    except HTTPException as e:
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")



@router.delete("/delete-product/{product_token}")
async def delete_product(
    product_token: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        product = db.query(Product).filter(Product.product_token == product_token, Product.user_id == user.id).first()

        if not product:
            raise HTTPException(status_code=404, detail="Product not found or not authorized")

        # === Delete product main image ===
        if product.product_image and os.path.exists(product.product_image):
            os.remove(product.product_image)

        # === Delete template zip file ===
        if product.template_url and os.path.exists(product.template_url):
            os.remove(product.template_url)

        # === Delete unzipped folder ===
        preview_path = product.preview_url.replace("/static/", "static/")
        preview_folder = os.path.dirname(preview_path)
        if os.path.exists(preview_folder):
            shutil.rmtree(preview_folder)

        # === Delete additional images ===
        product_images = db.query(ProductImages).filter(ProductImages.product_id == product.id).first()
        if product_images:
            image_paths = product_images.image_path.split(",")
            for img_path in image_paths:
                if img_path and os.path.exists(img_path):
                    os.remove(img_path)
            db.delete(product_images)

        # === Delete product details ===
        product_details = db.query(ProductDetails).filter(ProductDetails.product_id == product.id).first()
        if product_details:
            db.delete(product_details)

        # === Delete main product ===
        db.delete(product)
        db.commit()

        return {"message": "Product deleted successfully"}

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete product: {str(e)}")
