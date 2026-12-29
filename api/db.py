from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import SecretStr
from sqlalchemy import DateTime, ForeignKey, Index, JSON, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "sqlite:///data/india.db"
    seed_demo: bool = False
    demo_access: bool = False
    secure_cookie: bool = True
    admin_password: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-2.5-flash"
    currency: Literal["INR", "GBP"] = "INR"
    data_dir: Path = Path("data")


cfg = Settings()
cfg.data_dir.mkdir(exist_ok=True, parents=True)
engine = create_engine(cfg.database_url, pool_pre_ping=True)
if engine.dialect.name == "sqlite":

    @event.listens_for(engine, "connect")
    def setup(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=15000")


Session = sessionmaker(engine, expire_on_commit=False)


def database():
    with Session() as session:
        yield session


def now():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    name: Mapped[str] = mapped_column(primary_key=True)
    digest: Mapped[str | None]
    role: Mapped[str]
    active: Mapped[bool] = mapped_column(default=True)


class Login(Base):
    __tablename__ = "sessions"
    token: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(ForeignKey("users.name", ondelete="CASCADE"))
    expires: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class Audit(Base):
    __tablename__ = "audit"
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    actor: Mapped[str]
    action: Mapped[str]


class Store(Base):
    __tablename__ = "stores"
    name: Mapped[str] = mapped_column(primary_key=True)


class Product(Base):
    __tablename__ = "products"
    sku: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    category: Mapped[str]


class Customer(Base):
    __tablename__ = "customers"
    code: Mapped[str] = mapped_column(primary_key=True)


class Batch(Base):
    __tablename__ = "batches"
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    filename: Mapped[str]
    report: Mapped[dict] = mapped_column(JSON)


class Sale(Base):
    __tablename__ = "sales"
    line_id: Mapped[str] = mapped_column(primary_key=True)
    order_id: Mapped[str]
    day: Mapped[date] = mapped_column(index=True)
    store: Mapped[str] = mapped_column(ForeignKey("stores.name"))
    sku: Mapped[str] = mapped_column(ForeignKey("products.sku"))
    customer: Mapped[str | None] = mapped_column(ForeignKey("customers.code"))
    qty: Mapped[int]
    price: Mapped[int]
    cost: Mapped[int]
    batch_id: Mapped[int] = mapped_column(ForeignKey("batches.id"))
    __table_args__ = (Index("sales_scope", "store", "sku", "day"),)


class Stock(Base):
    __tablename__ = "stock"
    store: Mapped[str] = mapped_column(ForeignKey("stores.name"), primary_key=True)
    sku: Mapped[str] = mapped_column(ForeignKey("products.sku"), primary_key=True)
    day: Mapped[date] = mapped_column(primary_key=True, index=True)
    units: Mapped[int]
    cost: Mapped[int]


class Run(Base):
    __tablename__ = "runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    store: Mapped[str | None] = mapped_column(ForeignKey("stores.name"))
    sku: Mapped[str | None] = mapped_column(ForeignKey("products.sku"))
    cutoff: Mapped[date]
    batch_id: Mapped[int] = mapped_column(ForeignKey("batches.id"))
    mlflow_id: Mapped[str] = mapped_column(unique=True)
    result: Mapped[dict] = mapped_column(JSON)


class Facility(Base):
    """One stockroom per location. Capacity and unit volumes use litres."""

    __tablename__ = "facilities"
    store: Mapped[str] = mapped_column(ForeignKey("stores.name"), primary_key=True)
    capacity_l: Mapped[int]


class Packaging(Base):
    __tablename__ = "packaging"
    sku: Mapped[str] = mapped_column(ForeignKey("products.sku"), primary_key=True)
    volume_l: Mapped[float]
