import random
import string
from uuid import uuid4
from sqlalchemy import (
    Column, Integer, String, Float, ForeignKey, Boolean, DateTime, Enum, Text
)

from sqlalchemy.orm import relationship, declarative_base, backref
from datetime import datetime
import pytz

# Set India time zone (IST)
india_tz = pytz.timezone('Asia/Kolkata')

Base = declarative_base()
user_token = str(uuid4())
ROLE_MAPPING = {
    'user': 1,
    'admin': 3,
    'seller': 2
}

# ✅ 1. User Table
class User(Base):
    __tablename__ = 'users'

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), unique=True, nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    password = Column(String(255), nullable=False)  # Hashed password
    role = Column(Integer, nullable=False, default=ROLE_MAPPING['user'])  # Default to 'user'
    full_name = Column(String(150))
    phone_number = Column(String(15))
    user_token = Column(String(255), nullable=False, default=user_token)
    created_at = Column(DateTime, default=lambda: datetime.now(india_tz))
    kyc_verified = Column(Boolean, default=False)

    # Relationships with cascade delete
    kyc = relationship('KYC', uselist=False, back_populates='user', cascade='all, delete')
    wallet = relationship('Wallet', uselist=False, back_populates='user', cascade='all, delete')
    payout_wallet = relationship('PayOutWallet', uselist=False, back_populates='user', cascade='all, delete')
    products = relationship('Product', back_populates='seller', cascade='all, delete')
    purchase = relationship("PurchaseUser", back_populates="user", cascade="all, delete-orphan")
    #cart =relationship("Cart", back_populates="user", cascade="all, delete-orphan")

    purchases = relationship('Purchase', back_populates='user', cascade='all, delete')
    payouts = relationship('Payout', back_populates='seller', cascade='all, delete')
    account = relationship('Account', uselist=False, back_populates='user', cascade='all, delete')
    # ✅ Add relationship for Company
    company = relationship("Company", uselist=False, back_populates="user", cascade="all, delete")
    reviews = relationship("Review", back_populates="user", cascade="all, delete")
    comments = relationship("Comment", back_populates="user", cascade="all, delete")
    margin = relationship('MarginSetup', uselist=False, back_populates='seller', cascade='all, delete')
    email_preferences = relationship("EmailPreference", uselist=False, back_populates="user", cascade="all, delete")
    company_docs = relationship("CompanyDocument", back_populates="user", cascade="all, delete-orphan")
    company_director = relationship("CompanyDirector", back_populates="user", cascade="all, delete-orphan")
    # In your User model
    bank_accounts = relationship("UserBankAccount", back_populates="user", cascade="all, delete-orphan")
    api_merchant = relationship('ApiMerchantSetup', uselist=False, back_populates='user', cascade='all, delete')
    api_merchants_credential  = relationship('ApiMerchantCredential', uselist=False, back_populates='user', cascade='all, delete')
    ticket_sizes = relationship("TicketSize", back_populates="user", cascade="all, delete-orphan")
    txn_settled= relationship('TransactionSettled', back_populates='user', cascade='all, delete')
    payout_bank_accounts=relationship("PayoutBankAccount", back_populates="user", cascade="all, delete-orphan")
class Company(Base):
    __tablename__ = "company"

    id = Column(Integer, primary_key=True, index=True)
    company_name = Column(String(150), nullable=False)
    company_logo = Column(String(255))  # Path to logo image
    company_address = Column(String(255))
    no_of_employees = Column(Integer, default=1)

    # ✅ One-to-One Relationship with User
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    user = relationship("User", back_populates="company")

# ✅ 2. KYC Table
class KYC(Base):
    __tablename__ = 'kyc'

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'))
    document_type = Column(String(50))  # e.g., PAN, Aadhar
    document_number = Column(String(50), unique=True, nullable=False)
    document_img = Column(Text)
    verified = Column(Boolean, default=False)
    submission_date = Column(DateTime, default=lambda: datetime.now(india_tz))

    # Relationship
    user = relationship('User', back_populates='kyc')


# ✅ 3. Account Table
class Account(Base):
    __tablename__ = 'accounts'

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), unique=True)
    account_number = Column(String(50), unique=True, nullable=False)
    bank_name = Column(String(100), nullable=False)
    ifsc_code = Column(String(20), nullable=False)
    account_holder_name = Column(String(150), nullable=False)
    verified = Column(Boolean, default=False)
    added_at = Column(DateTime, default=lambda: datetime.now(india_tz))

    # Relationship
    user = relationship('User', back_populates='account')


# ✅ 4. Wallet Table
class Wallet(Base):
    __tablename__ = 'wallet'

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), unique=True)
    balance = Column(Float, default=0.0)
    last_updated = Column(DateTime, default=lambda: datetime.now(india_tz))

    # Relationship
    user = relationship('User', back_populates='wallet')
    wallet_transactions = relationship('WalletTransaction', back_populates='wallet', cascade='all, delete')

# ✅ 5. Wallet Table
class PayOutWallet(Base):
    __tablename__ = 'payout_wallet'

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), unique=True)
    balance = Column(Float, default=0.0)
    last_updated = Column(DateTime, default=lambda: datetime.now(india_tz))

    # Relationship
    user = relationship('User', back_populates='payout_wallet')
    wallet_transactions = relationship('WalletTransaction', back_populates='payout_wallet', cascade='all, delete')



# ✅ 6. Product Table
class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    slug = Column(String(100), unique=True, nullable=False)
    description = Column(Text, nullable=True)
    is_featured = Column(Boolean, default=False)

    # Relationship
    products = relationship("Product", backref="category", primaryjoin="Category.name == foreign(Product.category_name)")



class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    product_name = Column(String(150), nullable=False)
    title =Column(Text, nullable=False)
    description=Column(Text, nullable=False)
    author=Column(String(150), nullable=False)
    tags= Column(String(150))
    licenseType=Column(String(150), nullable=False)
    technology =Column(String(150), nullable=False)
    file_size=Column(String(150), nullable=False)
    product_token = Column(String(255), unique=True, default=lambda: Product.generate_token())
    category_name = Column(String(100), nullable=False)  # Category name for filtering
    product_image = Column(String(100), nullable=False)
    product_price = Column(Float, nullable=False)
    total_reviews = Column(Integer, default=0)
    total_sales = Column(Integer, default=0)
    avg_rating = Column(Float, default=0.0)  # Average rating out of 5 stars
    total_comments = Column(Integer, default=0)
    total_downloads = Column(Integer, default=0)
    template_url = Column(String(255), nullable=False)  # URL for uploaded zip
    preview_url = Column(String(255), nullable=True)  # URL for template preview
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.now(india_tz))
    # Foreign key to User (uploaded by seller)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    seller = relationship("User", back_populates="products")
    transactions = relationship("WalletTransaction", backref="product")
    # Relationship with ProductDetails
    details = relationship("ProductDetails", uselist=False, back_populates="product", cascade="all, delete")
    product_images = relationship("ProductImages", uselist=False, back_populates="product", cascade="all, delete")
    purchase_items = relationship("PurchaseItem", back_populates="product", cascade="all, delete-orphan")
    purchases = relationship('Purchase', back_populates='product', cascade='all, delete')
    #purchase = relationship('Purchase_user', back_populates='product', cascade='all, delete')
    #pur = relationship("PurchaseItem", back_populates="product", cascade="all, delete-orphan")

    reviews = relationship("Review", back_populates="product", cascade="all, delete")
    comments = relationship("Comment", back_populates="product", cascade="all, delete")

    @staticmethod
    def generate_token(length=12):
        characters = string.ascii_uppercase + string.digits
        return ''.join(random.choices(characters, k=length))
# ✅ 7. Product Details Table
class ProductDetails(Base):
    __tablename__ = "product_details"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(Text)
    description = Column(Text)
    template_features = Column(Text)

    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), unique=True, nullable=False)
    product = relationship("Product", back_populates="details")

# Multiple image rows for one product
class ProductImages(Base):
    __tablename__ = "product_images"
    id = Column(Integer, primary_key=True, index=True)
    image_path = Column(String(250))
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    product = relationship("Product", back_populates="product_images")

# Review Model
class Review(Base):
    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    rating = Column(Float, nullable=False)  # Rating out of 5
    created_at = Column(DateTime, default=datetime.now(india_tz))
    comment_text = Column(Text)
    product = relationship("Product", back_populates="reviews")
    user = relationship("User", back_populates="reviews")


# Comment Model
class Comment(Base):
    __tablename__ = "comments"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    comment_text = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.now(india_tz))

    product = relationship("Product", back_populates="comments")
    user = relationship("User", back_populates="comments")


class Purchase(Base):
    __tablename__ = 'purchases'

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'))
    product_id = Column(Integer, ForeignKey('products.id', ondelete='CASCADE'))
    amount_paid = Column(Float, nullable=False)
    commission = Column(Float, default=0.0)
    earning = Column(Float, default=0.0)
    purchase_date = Column(DateTime, default=lambda: datetime.now(india_tz))
    transaction_status = Column(Enum('pending', 'completed', 'failed'), default='pending')

    # Relationships
    user = relationship('User', back_populates='purchases')
    product = relationship('Product', back_populates='purchases')


# ✅ 9. Margin Setup Table
class MarginSetup(Base):
    __tablename__ = 'margin_setup'

    id = Column(Integer, primary_key=True, index=True)
    seller_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'))
    admin_margin_percentage = Column(Float, default=10.0)
    seller_margin_percentage = Column(Float, default=90.0)
    created_at = Column(DateTime, default=lambda: datetime.now(india_tz))

    # Relationship
    seller = relationship('User', back_populates='margin')


# ✅ 10. Payout Table
class Payout(Base):
    __tablename__ = 'payouts'

    id = Column(Integer, primary_key=True, index=True)
    seller_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'))
    amount = Column(Float, nullable=False)
    payout_status = Column(Enum('pending', 'completed', 'failed'), default='pending')
    reference_id = Column(String(100), unique=True, nullable=True)
    requested_at = Column(DateTime, default=lambda: datetime.now(india_tz))
    processed_at = Column(DateTime, nullable=True)

    # Relationship
    seller = relationship('User', back_populates='payouts')


# ✅ 11. Admin Settings Table (Optional)
class AdminSettings(Base):
    __tablename__ = 'admin_settings'

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(100), unique=True)
    value = Column(String(255))
    updated_at = Column(DateTime, default=lambda: datetime.now(india_tz))

class EmailPreference(Base):
    __tablename__ = "email_preferences"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    marketing_emails = Column(Boolean, default=True)
    update_emails = Column(Boolean, default=True)

    user = relationship("User", back_populates="email_preferences")


class CompanyDocument(Base):
    __tablename__ = 'company_documents'

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    # Company Docs
    business_type = Column(String(54))
    gst_no = Column(String(30), unique=True,)
    moa = Column(Text)
    aoa = Column(Text)
    coi_certificate =Column(Text)
    gst_certificate = Column(Text)
    company_pan_img = Column(Text)
    coi_number = Column(String(50), unique=True)
    company_pan = Column(String(20), unique=True)
    # Other Docs

    rent_agreement_or_electricity = Column(Text)
    board_resolution = Column(Text)
    criminal_undertaking = Column(Text)
    cancel_cheque = Column(Text)
    bank_statement = Column(Text)
    bou_doc = Column(Text)
    # Director KYC
    # Company Details
    company_name = Column(String(150))
    website_url = Column(String(255))
    ip_address = Column(String(45))
    cin_no = Column(String(30))
    company_email = Column(String(100))
    company_contact_number = Column(String(100))
    # Policy URLs
    company_policy_url = Column(String(255))
    terms_policy_url = Column(String(255))
    refund_policy_url = Column(String(255))
    privacy_policy_url = Column(String(255))
    shipping_policy_url = Column(String(255))
    approval = Column(Boolean, default=False)
    user = relationship("User", back_populates="company_docs")



class CompanyDirector(Base):
    __tablename__ = 'company_directors'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    member_type = Column(String(20), nullable=False)  # allow 'director' or 'shareholder'
    director_name = Column(String(20), nullable=False)
    director_aadhaar = Column(String(20), unique=True, nullable=False)
    director_pan = Column(String(20), unique=True, nullable=False)
    director_aadhaar_img = Column(String(255), unique=True, nullable=False)
    director_pan_img = Column(String(255), unique=True, nullable=False)
    director_share = Column(Float, nullable=False)

    approval = Column(Boolean, default=False)

    user = relationship("User", back_populates="company_director")

class UserBankAccount(Base):
    __tablename__ = 'user_bank_accounts'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))

    account_holder_name = Column(String(100), nullable=False)
    account_number = Column(String(30), nullable=False)
    ifsc_code = Column(String(20), nullable=False)
    bank_name = Column(String(100), nullable=True)
    bank_branch = Column(String(100), nullable=True)
    account_type = Column(String(20), nullable=True)  # e.g., "savings", "current"
    bank_address = Column(String(255), nullable=True)
    is_primary = Column(Boolean, default=False)
    approval = Column(Boolean, default=False)

    user = relationship("User", back_populates="bank_accounts")


class Customer(Base):
    __tablename__ = "customers"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255))
    email = Column(String(255), unique=True, index=True)
    phone = Column(String(20), unique=True, index=True)
    role = Column(Integer, nullable=False, default=ROLE_MAPPING['user'])
    customer_id = Column(String(255), unique=True, index=True)
    created_at = Column(DateTime, default=lambda: datetime.now(india_tz))
    transactions = relationship("WalletTransaction", backref="customer")


import enum

class TransactionTypeEnum(str, enum.Enum):
    PayIn = "PayIn"
    PayOut = "PayOut"
    Settled="Settled"
# ✅ 5. Wallet Transaction Table
class WalletTransaction(Base):
    __tablename__ = 'wallet_transactions'

    id = Column(Integer, primary_key=True, index=True)
    wallet_id = Column(Integer, ForeignKey('wallet.id', ondelete='CASCADE'))
    payout_wallet_id = Column(Integer, ForeignKey('payout_wallet.id', ondelete='CASCADE'))
    transaction_type = Column(Enum(TransactionTypeEnum), nullable=False)
    credit_debit = Column(String(15))  # 1 = credit, 2 = debit
    order_id = Column(String(255))
    order_token = Column(String(255))
    payIn_mode = Column(Text)
    status = Column(String(15), default="pending") # 1 = success, 2 = pending, 3 = failed
    customer_id = Column(Integer, ForeignKey("customers.id"))
    product_id = Column(Integer, ForeignKey("products.id"))
    amount = Column(Float, nullable=False)
    settle_amount = Column(Float, default=0.0)
    balance_amount = Column(Float, default=0.0)
    gst = Column(Float, default=0.0)
    reference_id = Column(String(100))  # Order ID or payout reference
    txn_id = Column(String(100))
    description = Column(String(255))
    created_at = Column(DateTime, default=lambda: datetime.now(india_tz))

    # Relationship
    wallet = relationship('Wallet', back_populates='wallet_transactions')
    payout_wallet = relationship('PayOutWallet', back_populates='wallet_transactions')

class ApiProviderSetup(Base):
    __tablename__ = 'api_provider_setup'

    id = Column(Integer, primary_key=True, index=True)
    provider_name =  Column(String(255))
    payIn_upi_charges = Column(Float, default=0.0)
    payIn_credit_card_charges = Column(Float, default=0.0)
    debit_card_charges = Column(Float, default=0.0)
    payIn_wallet_charges = Column(Float, default=0.0)
    payIn_other_charges = Column(Float, default=0.0)
    payOut_neft_charges = Column(Float, default=0.0)
    payOut_upi_charges = Column(Float, default=0.0)
    payOut_imps_charges = Column(Float, default=0.0)
    payOut_rtgs_charges = Column(Float, default=0.0)
    payOut_other_charges = Column(Float, default=0.0)
    provider_client_id = Column(Text)
    provider_secret_key =Column(Text)
    salt_key =Column(Text)
    salt_key2 =Column(Text)
    salt_key3=Column(Text)
    created_at = Column(DateTime, default=lambda: datetime.now(india_tz))
    merchants = relationship("ApiMerchantSetup", back_populates="provider", cascade="all, delete-orphan")

class ApiMerchantSetup(Base):
    __tablename__ = 'api_merchants_setup'

    id = Column(Integer, primary_key=True, index=True)  # Add primary key
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    provider_id = Column(Integer, ForeignKey("api_provider_setup.id", ondelete="CASCADE"))

    user = relationship("User", back_populates="api_merchant")
    provider = relationship("ApiProviderSetup", back_populates="merchants")

    # Charges and credentials
    payIn_upi_charges = Column(Float, default=0.0)
    payIn_credit_card_charges = Column(Float, default=0.0)
    payIn_debit_card_charges = Column(Float, default=0.0)
    payIn_wallet_charges = Column(Float, default=0.0)
    payIn_other_charges = Column(Float, default=0.0)
    payOut_neft_charges = Column(Float, default=0.0)
    payOut_upi_charges = Column(Float, default=0.0)
    payOut_imps_charges = Column(Float, default=0.0)
    payOut_rtgs_charges = Column(Float, default=0.0)
    payOut_other_charges = Column(Float, default=0.0)


    created_at = Column(DateTime, default=lambda: datetime.now(india_tz))

import uuid

class ApiMerchantCredential(Base):
    __tablename__ = 'api_merchants_credentials'

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))

    user = relationship("User", back_populates="api_merchants_credential")

    client_id = Column(String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
    secret_key = Column(String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
    salt_key1 = Column(String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
    salt_key2 = Column(String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
    salt_key3 = Column(String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
    mid = Column(String(255), nullable=False, unique=True)
    webhook=Column(String(255))
    created_at = Column(DateTime, default=lambda: datetime.now(india_tz))


class TicketSize(Base):
    __tablename__ = 'ticket_sizes'

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    size = Column(Float, nullable=False)  # or Integer, based on use-case
    created_at = Column(DateTime, default=lambda: datetime.now(india_tz))

    user = relationship("User", back_populates="ticket_sizes")

class AllowedOrigin(Base):
    __tablename__ = "allowed_origins"

    id = Column(Integer, primary_key=True, index=True)
    origin = Column(String(255), nullable=False)

class Cart(Base):
    __tablename__ = "carts"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)

    # Relationship
    user = relationship("User", backref=backref("cart", uselist=False, cascade="all, delete"))
    cart_items = relationship("CartItem", back_populates="cart", cascade="all, delete-orphan")

class CartItem(Base):
    __tablename__ = "cart_items"

    id = Column(Integer, primary_key=True)
    cart_id = Column(Integer, ForeignKey("carts.id", ondelete="CASCADE"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)

    # Relationships
    cart = relationship("Cart", back_populates="cart_items")
    product = relationship("Product")

class PurchaseUser(Base):
    __tablename__ = "purchases_user"

    id = Column(String(50), primary_key=True)  # Order ID from payment gateway
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    total_amount = Column(Float, nullable=False)
    purchase_date = Column(DateTime, default=datetime.now(india_tz))
    txn_id = Column(String(250))  # Transaction ID from gateway
    status = Column(String(20), default="pending")  # success / failed / pending
    payment_url=Column(String(250))
    # Relationships
    user = relationship("User", back_populates="purchase")
    items = relationship("PurchaseItem", back_populates="purchase", cascade="all, delete-orphan")


class PurchaseItem(Base):
    __tablename__ = "purchase_items"

    id = Column(Integer, primary_key=True)
    purchase_id = Column(String(50), ForeignKey("purchases_user.id", ondelete="CASCADE"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    quantity = Column(Integer, nullable=False)
    price_per_unit = Column(Float, nullable=False)

    # Relationships
    purchase = relationship("PurchaseUser", back_populates="items")
    product = relationship("Product")


class TransactionSettled(Base):
    __tablename__ = 'transactions_settled'

    id = Column(Integer, primary_key=True, index=True)
    txn_id = Column(String(250), unique=True, index=True)
    amount = Column(Float, nullable=False)
    status = Column(String(250), default="success")
    txn_type=Column(String(250), default="debit")
    settled_date = Column(DateTime, nullable=True)
    created_date = Column(DateTime, default=lambda: datetime.now(india_tz))

    user_id = Column(Integer, ForeignKey("users.id",  ondelete="CASCADE"))
    user = relationship("User", back_populates="txn_settled")

class PayoutBankAccount(Base):
    __tablename__ = 'payout_bank_accounts'

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))

    account_holder_name = Column(String(100), nullable=False)
    account_number = Column(String(30), nullable=False)
    ifsc_code = Column(String(20), nullable=False)
    bank_name = Column(String(100), nullable=True)
    bank_branch = Column(String(100), nullable=True)
    account_type = Column(String(20), nullable=True)
    bank_address = Column(String(255), nullable=True)
    is_validate = Column(Boolean, default=False)

    user = relationship("User", back_populates="payout_bank_accounts")