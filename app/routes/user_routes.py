from typing import List
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy import and_
from sqlalchemy.orm import Session
from starlette import status

from app.crud.instamojo import create_instamojo_payment_for_user, create_instamojo_payment
from app.crud.sab_paisa import generate_payment_link_new_test
from app.models.models import Purchase, EmailPreference, Cart, CartItem, Product, PurchaseItem, PurchaseUser
from app.schemas.instamojo import PaymentRequest
from app.schemas.user_schemas import *
from app.crud.user_crud import *
from app.utils.authenticate import get_current_user
from app.utils.database import get_db
import humanize

from app.utils.hash_utils import verify_password

router = APIRouter()


@router.post("/signUp", response_model=SuccessResponse, status_code=201)
def create_new_user(user: UserCreate, db: Session = Depends(get_db)):
    existing_user = get_user_by_username(db, user.username) or get_user_by_email(db, user.email)
    if existing_user:
        if existing_user:
            raise HTTPException(
                status_code=400,
                detail="Email or Username already registered. Please choose a different email or username."
            )
    create_user(db, user)  # you don’t need to return the created user now
    return {"success": True}


@router.get("/user/profile", response_model=UserProfile)
def read_user_profile(user: User = Depends(get_current_user)):
    created_at_datetime = user.created_at
    profile = {
        "full_name": user.full_name,
        "email": user.email,
        "created_at": humanize.naturaltime(datetime.now() - created_at_datetime)
    }
    return profile

    #return user


@router.put("/user/profile", response_model=UserProfile)
def update_user_profile(data: UserProfileUpdate, db: Session = Depends(get_db),user: User = Depends(get_current_user)):
    #user = db.query(User).filter(User.id == 1).first()  # Replace with auth logic

    user.full_name = data.full_name
    #user.email = data.email
    db.commit()
    created_at_datetime = user.created_at
    return UserProfile(
        #id=user.id,
        full_name=user.full_name,
        email=user.email,
        created_at=humanize.naturaltime(datetime.now() - created_at_datetime),
        #kyc_verified=user.kyc_verified,
    )


@router.get("/user/purchase-history1", response_model=List[PurchaseHistoryItem])
def get_purchase_history1(user: User=Depends(get_current_user), db: Session = Depends(get_db)):
    purchases = db.query(Purchase).filter(Purchase.user_id == user.id).all()

    response = []
    for p in purchases:
        item = {
            "id": f"ord-{p.id}",
            "date": p.purchase_date.strftime("%Y-%m-%d"),
            "template": p.product.product_name,
            "price": p.amount_paid,
            "templateId": str(p.product.id)
        }
        response.append(item)
    return response
@router.get("/user/purchase-history", response_model=List[PurchaseHistoryItem])
def get_purchase_history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    purchases = db.query(PurchaseUser).filter(and_(PurchaseUser.user_id == user.id, PurchaseUser.status=="success")).all()

    response = []
    for p in purchases:
        for item in p.items:  # iterate through PurchaseItem
            product = item.product
            history_item = {
                "id": f"ord-{p.id}",
                "date": p.purchase_date.strftime("%Y-%m-%d"),
                "template": product.product_name,
                "price": item.price_per_unit,  # or item.price_per_unit * item.quantity
                "download_link": f"https://templamart.com/{product.template_url}",
                "templateId": str(product.product_token)
            }
            response.append(history_item)

    return response

@router.post("/user/password-update")
def update_password(data: PasswordUpdate, user: User=Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(data.current_password, user.password):
        raise HTTPException(status_code=400, detail="Current password is incorrect")

    if data.new_password != data.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match")

    user.password = hash_password(data.new_password)
    db.commit()
    return {"message": "Password updated successfully"}

@router.post("/user/email-preferences")
def update_email_preferences(prefs: EmailPreferences, user: User=Depends(get_current_user), db: Session = Depends(get_db)):
    email_pref = db.query(EmailPreference).filter(EmailPreference.user_id == user.id).first()
    if not email_pref:
        email_pref = EmailPreference(user_id=user.id)
        db.add(email_pref)

    email_pref.marketing_emails = prefs.marketing_emails
    email_pref.update_emails = prefs.update_emails
    db.commit()
    return {"message": "Preferences updated successfully"}



# routers/cart.py


# Utility: Get or create cart for current user
def get_or_create_cart(db: Session, user: User):
    cart = db.query(Cart).filter_by(user_id=user.id).first()
    if not cart:
        cart = Cart(user_id=user.id)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart

# ✅ Add to cart
@router.post("/add_to_cart", status_code=status.HTTP_201_CREATED)
def add_to_cart(item: CartItemCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    product = db.query(Product).filter(Product.product_token==item.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found or inactive")

    cart = get_or_create_cart(db, current_user)

    cart_item = db.query(CartItem).filter_by(cart_id=cart.id, product_id=product.id).first()
    if cart_item:
        cart_item.quantity += item.quantity
    else:
        cart_item = CartItem(cart_id=cart.id, product_id=product.id, quantity=item.quantity)
        db.add(cart_item)

    db.commit()
    return {"message": "Item added to cart successfully."}

# 🔄 Update quantity
@router.put("/update_cart/{product_id}", status_code=status.HTTP_200_OK)
def update_cart_item(product_id: str, item: CartItemUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    product = db.query(Product).filter(Product.product_token == product_id).first()
    cart = get_or_create_cart(db, current_user)
    cart_item = db.query(CartItem).filter_by(cart_id=cart.id, product_id=product.id).first()

    if not cart_item:
        raise HTTPException(status_code=404, detail="Cart item not found")

    cart_item.quantity = item.quantity
    db.commit()
    return {"message": "Cart item updated successfully."}

# ❌ Remove from cart
@router.delete("/remove_cart/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_from_cart(product_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    product = db.query(Product).filter(Product.product_token == product_id).first()

    cart = get_or_create_cart(db, current_user)
    cart_item = db.query(CartItem).filter_by(cart_id=cart.id, product_id=product.id).first()

    if not cart_item:
        raise HTTPException(status_code=404, detail="Cart item not found")

    db.delete(cart_item)
    db.commit()
    return
@router.get("/get_cart", status_code=200)
def get_cart_items(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    cart = db.query(Cart).filter_by(user_id=current_user.id).first()

    if not cart:
        return {}

    cart_items = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id)
        .join(Product)
        .all()
    )

    items = []
    total_price = 0.0
    for item in cart_items:
        product = item.product
        item_total = product.product_price * item.quantity
        total_price += item_total
        items.append({
            "id": product.product_token,
            "title": product.product_name,
            "image": f"https://templamart.com/{product.product_image}",
            "price": product.product_price,
            "quantity": item.quantity,

        })

    return items #{"cart": items,"total_price": total_price}

@router.post("/create_payment")
def create_payment(
    request: CreatePaymentRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if not request.items:
        raise HTTPException(status_code=401, detail="No items provided.")

    # Total amount
    total_amount = sum(item.total_price for item in request.items)
    product_token = request.items[0].product_id if request.items else None
    if not product_token:
        raise HTTPException(status_code=400, detail="No product token found in request.")
    customer_id = str(uuid4())
    # Create Instamojo Payment
    try:
        payload=PaymentRequest(amount=total_amount,
            buyer_name=current_user.full_name,
            email=current_user.email,
            phone=current_user.phone_number,
            allow_repeated_payments=False,)
        payment_result = generate_payment_link_new_test(
            payload, product_token,customer_id)

    except HTTPException as e:
        #print(f"❌ [Instamojo Payment Error] Code: {e.status_code} | Detail: {e.detail}")
        raise HTTPException(
            status_code=e.status_code,
            detail={
                "error": "Payment gateway failed",
                "source": "Instamojo",
                "details": e.detail
            }
        )
    # Create DB Records
    try:
        purchase = PurchaseUser(
            id=payment_result["order_id"],
            user_id=current_user.id,
            total_amount=total_amount,
            status="pending",
            payment_url=payment_result['gateway_url']
        )
        db.add(purchase)
        db.flush()

        for item in request.items:
            product = db.query(Product).filter_by(product_token=item.product_id).first()
            if not product:
                raise HTTPException(status_code=404, detail=f"Product {item.product_id} not found.")

            purchase_item = PurchaseItem(
                purchase_id=purchase.id,
                product_id=product.id,
                quantity=item.quantity,
                price_per_unit=item.price
            )
            db.add(purchase_item)

        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=404, detail=f"Database Error: {str(e)}")

    return {
        "payment_url":  payment_result['gateway_url'],
        "status": "created"
    }
