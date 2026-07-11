# =====================================
# FULL PRODUCTION BACKEND - CARD SHOP (FIXED)
# =====================================

from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine, Column, String, Integer, Float
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
import uuid, time

# =====================
# CONFIG
# =====================

DATABASE_URL = "sqlite:///./prod.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

app = FastAPI()

# =====================
# CORS
# =====================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# =====================
# DATABASE MODELS
# =====================

class Order(Base):
    __tablename__ = "orders"

    id = Column(String, primary_key=True, index=True)
    type = Column(String)
    amount = Column(Integer)
    status = Column(String, default="pending")
    content = Column(String)
    created_at = Column(Float)
    expired_at = Column(Float)
    card_id = Column(Integer, nullable=True)  # 🔥 FIX QUAN TRỌNG
    user_id = Column(Integer)

class Card(Base):
    __tablename__ = "cards"

    id = Column(Integer, primary_key=True, index=True)
    type = Column(String)
    value = Column(Integer)
    code = Column(String)
    serial = Column(String)
    status = Column(String, default="available")

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True)
    password = Column(String)

Base.metadata.create_all(bind=engine)

# =====================
# DB DEPENDENCY
# =====================

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# =====================
# CREATE ORDER
# =====================

@app.post("/api/create-order")
def create_order(type: str, amount: int, user_id: int, db: Session = Depends(get_db)):
    order_id = str(uuid.uuid4())[:8]
    content = f"ORD_{order_id}"

    now = time.time()

    order = Order(
        id=order_id,
        type=type,
        amount=amount,
        status="pending",
        content=content,
        created_at=now,
        expired_at=now + 900,
	user_id=user_id
    )

    db.add(order)
    db.commit()

    return {
        "order_id": order_id,
        "content": content,
        "amount": amount
    }

# =====================
# DELIVER CARD (FIXED)
# =====================

def deliver_card(order_id: str):
    db = SessionLocal()

    try:
        order = db.query(Order).filter(Order.id == order_id).first()

        if not order or order.status != "paid":
            return

        card = db.query(Card).filter(
            Card.type == order.type,
            Card.value == order.amount,
            Card.status == "available"
        ).first()

        if not card:
            order.status = "error"
            db.commit()
            return

        card.status = "sold"
        order.card_id = card.id   # 🔥 FIX CHÍNH
        order.status = "done"

        db.commit()
    finally:
        db.close()

# =====================
# FAKE PAYMENT (MANUAL)
# =====================

@app.post("/api/fake-pay/{order_id}")
def fake_pay(order_id: str, db: Session = Depends(get_db)):
    order = db.query(Order).filter(Order.id == order_id).first()

    if not order:
        raise HTTPException(404, "Not found")

    if order.status != "pending":
        return {"msg": "Order already processed"}

    order.status = "paid"
    db.commit()

    deliver_card(order_id)

    return {"msg": "Thanh toán thành công"}

# =====================
# CHECK ORDER STATUS
# =====================

@app.get("/api/order/{order_id}")
def get_order(order_id: str, db: Session = Depends(get_db)):
    order = db.query(Order).filter(Order.id == order_id).first()

    if not order:
        raise HTTPException(404, "Not found")

    return {"status": order.status}

# =====================
# GET RESULT (FIXED)
# =====================

@app.get("/api/result/{order_id}")
def get_result(order_id: str, db: Session = Depends(get_db)):
    order = db.query(Order).filter(Order.id == order_id).first()

    if not order or order.status != "done":
        raise HTTPException(400, "Not ready")

    card = db.query(Card).filter(Card.id == order.card_id).first()

    if not card:
        raise HTTPException(404, "Card not found")

    return {
        "code": card.code,
        "serial": card.serial
    }

# =====================
# SEED DATA
# =====================

def seed():
    db = SessionLocal()
    if db.query(Card).count() == 0:
        db.add_all([
            Card(type="Viettel", value=50000, code="1111 2222 3333", serial="SN001"),
            Card(type="Viettel", value=100000, code="4444 5555 6666", serial="SN002"),
        ])
        db.commit()
    db.close()

seed()
@app.post("/api/register")
def register(username: str, password: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == username).first()

    if user:
        raise HTTPException(400, "Username đã tồn tại")

    new_user = User(username=username, password=password)
    db.add(new_user)
    db.commit()

    return {"msg": "Đăng ký thành công"}