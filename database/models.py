import datetime
from uuid import uuid4, UUID


from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKey,
    Float,
    CHAR,
    BINARY,
)
from sqlalchemy.types import TypeDecorator
from sqlalchemy.orm import relationship, DeclarativeBase
from sqlalchemy import MetaData
from sqlalchemy.sql import sqltypes

metadata = MetaData()


class Base(DeclarativeBase):
    metadata = metadata


class GUID(TypeDecorator):
    impl = CHAR(36)
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name != "postgresql":
            if dialect.name != "mssql":
                return dialect.type_descriptor(self.impl)
            from sqlalchemy.dialects.mssql import UNIQUEIDENTIFIER

            return dialect.type_descriptor(UNIQUEIDENTIFIER())
        from sqlalchemy.dialects.postgresql import UUID as PG_ID

        return dialect.type_descriptor(PG_ID(as_uuid=True))

    def process_bind_param(self, value, dialect):
        if not isinstance(value, UUID):
            if isinstance(value, str):
                if "-" in value and value.count("-") == 4 and not UUID(str(value)):
                    raise ValueError("Error, {value} -> not of type str or [UUID]")
            return value
        return value if dialect.name.startswith("post") else str(value)

    def process_result_value(self, value: sqltypes.UUID, dialect=None):
        if value:
            return str(value)


class AdminUser(Base):
    __tablename__ = "admin_users"
    metadata

    id = Column(
        GUID,
        default=uuid4,
        unique=True,
        nullable=False,
        primary_key=True,
    )
    fullnames = Column(String(50), nullable=False)
    email = Column(String(100), nullable=False, unique=True)
    password = Column(BINARY, nullable=False, unique=True)
    otp = Column(String(256), nullable=False, unique=True)
    created = Column(DateTime, default=datetime.datetime.now, nullable=False)
    updated = Column(DateTime, nullable=True)
    inventory_rel = relationship(
        "Inventory",
        backref="admin_users",
        uselist=True,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    users_rel = relationship(
        "Users",
        backref="admin_users",
        uselist=True,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    expense_rel = relationship(
        "OperationExpenses",
        backref="admin_users",
        uselist=True,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __init__(self, **kw):
        super().__init__(**kw)

    def table_size(self):
        for k, v in metadata.tables.items():
            if k == self.__tablename__:
                return v.__sizeof__()
        return metadata.tables.__sizeof__()

    def __repr__(self):
        return f"User: (id={self.id}, fullnames={self.fullnames}, email={self.email}, password={self.password}, otp={self.otp}, created={self.created}, updated={self.updated})"


class Inventory(Base):
    __tablename__ = "inventory"

    id = Column(GUID, default=uuid4, unique=True, nullable=False, primary_key=True)
    category = Column(String(100), unique=False, nullable=False)
    stock = Column(Integer, nullable=False, default=0)
    total = Column(Float, nullable=False, default=0)
    mode = Column(String(30), nullable=False, name="mode", default="cash")
    user_id = Column(
        GUID,
        ForeignKey("admin_users.id", name="user_id", ondelete="CASCADE"),
        nullable=False,
    )
    flag = Column(String(30), nullable=False, default="non-asset")
    created = Column(DateTime, default=datetime.datetime.now, nullable=False)
    updated = Column(DateTime, nullable=True)
    catalog_rel = relationship(
        "Catalog",
        backref="inventory",
        cascade="all, delete-orphan",
        uselist=True,
        passive_deletes=True,
    )

    def __init__(self, **kw):
        super().__init__(**kw)

    def table_size(self):
        for k, v in metadata.tables.items():
            if k == self.__tablename__:
                return v.__sizeof__()
        return metadata.tables.__sizeof__()

    def __repr__(self):
        return f"Inventory: (id={self.id}, category={self.category}, stock={self.stock}, total={self.total}, mode={self.mode} user_id={self.user_id}, flag={self.flag} created={self.created}, updated={self.updated})"


class Catalog(Base):
    __tablename__ = "catalog"

    id = Column(
        GUID, unique=True, primary_key=True, nullable=False, default=uuid4, name="id"
    )
    product_name = Column(String(100), nullable=False, name="product_name")
    stock = Column(Integer, nullable=False, name="stock", default=0)
    min_stock = Column(Integer, nullable=False, default=0)
    sku = Column(String(50), nullable=True, unique=True)
    barcode = Column(Integer, nullable=True)
    price = Column(Float, nullable=False, name="price")
    i_id = Column(
        GUID,
        ForeignKey("inventory.id", ondelete="CASCADE", name="i_id"),
        nullable=False,
    )
    created = Column(DateTime, default=datetime.datetime.now, nullable=False)
    updated = Column(DateTime, nullable=True)
    sales_rel = relationship(
        "Sales",
        backref="catalog",
        cascade="all, delete-orphan",
        uselist=True,
        passive_deletes=True,
    )
    creditors_rel = relationship(
        "Creditors",
        backref="catalog",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __init__(self, **kw):
        super().__init__(**kw)

    def table_size(self):
        for k, v in metadata.tables.items():
            if k == self.__tablename__:
                return v.__sizeof__()
        return metadata.tables.__sizeof__()

    def __repr__(self):
        return f"Catalog: (id={self.id}, product_name={self.product_name}, stock={self.stock}, min_stock={self.min_stock},price={self.price}, sku={self.sku}, barcode={self.barcode}, i_id={self.i_id}, created={self.created}, updated={self.updated})"


class Sales(Base):
    __tablename__ = "sales"

    id = Column(GUID, primary_key=True, default=uuid4, nullable=False, unique=True)
    p_id = Column(
        GUID,
        ForeignKey("catalog.id", name="p_id", ondelete="CASCADE"),
        nullable=False,
    )
    quantity = Column(Integer, default=0, nullable=False)
    total = Column(Float, nullable=False)
    mode = Column(String(30), nullable=False, default="cash")
    created = Column(DateTime, default=datetime.datetime.now, nullable=False)
    updated = Column(DateTime, nullable=True)
    credited_rel = relationship(
        "Credited",
        backref="sales",
        cascade="all, delete-orphan",
        uselist=True,
        passive_deletes=True,
    )

    def __init__(self, **kw):
        super().__init__(**kw)

    def table_size(self):
        for k, v in metadata.tables.items():
            if k == self.__tablename__:
                return v.__sizeof__()
        return metadata.tables.__sizeof__()

    def __repr__(self):
        return f"Sales: (id={self.id}, p_id={self.p_id}, quantity={self.quantity}, total={self.total}, mode={self.mode}, created={self.created}, updated={self.updated})"


class Credited(Base):
    __tablename__ = "credited"

    id = Column(GUID, default=uuid4, nullable=False, primary_key=True, unique=True)
    name = Column(String(50), nullable=False, unique=True)
    phone = Column(String(50), nullable=False, unique=True)
    amount = Column(Float, nullable=False)
    s_id = Column(
        GUID, ForeignKey("sales.id", ondelete="CASCADE", name="s_id"), nullable=False
    )
    created = Column(DateTime, default=datetime.datetime.now, nullable=False)
    updated = Column(DateTime, nullable=True)

    def __init__(self, **kw):
        super().__init__(**kw)

    def table_size(self):
        for k, v in metadata.tables.items():
            if k == self.__tablename__:
                return v.__sizeof__()
        return metadata.tables.__sizeof__()

    def __repr__(self):
        return f"(id={self.id}, name={self.name}, phone={self.phone}, amount={self.amount}, s_id={self.s_id}, created={self.created}, updated={self.updated})"


class Creditors(Base):
    __tablename__ = "creditors"

    id = Column(GUID, default=uuid4, nullable=False, primary_key=True, unique=True)
    name = Column(String(50), nullable=False, unique=True)
    phone = Column(String(50), nullable=False, unique=True)
    amount = Column(Float, nullable=False)
    p_id = Column(
        GUID, ForeignKey("catalog.id", ondelete="CASCADE", name="p_id"), nullable=False
    )
    created = Column(DateTime, default=datetime.datetime.now, nullable=False)
    updated = Column(DateTime, nullable=True)

    def __init__(self, **kw):
        super().__init__(**kw)

    def table_size(self):
        for k, v in metadata.tables.items():
            if k == self.__tablename__:
                return v.__sizeof__()
        return metadata.tables.__sizeof__()

    def __repr__(self):
        return f"(id={self.id}, name={self.name}, phone={self.phone}, amount={self.amount}, i_id={self.i_id}, p_id={self.p_id} created={self.created}, updated={self.updated})"


class OperationExpenses(Base):
    __tablename__ = "operation_expenses"

    id = Column(GUID, primary_key=True, nullable=False, unique=True, default=uuid4)
    expense = Column(String(50), nullable=False)
    reason = Column(String(150), nullable=False, unique=True)
    user_id = Column(
        GUID,
        ForeignKey("admin_users.id", name="users", ondelete="CASCADE"),
        nullable=False,
    )
    created = Column(DateTime, default=datetime.datetime.now, nullable=False)
    updated = Column(DateTime, nullable=True)

    def __init__(self, **kw):
        super().__init__(**kw)

    def table_size(self):
        for k, v in metadata.tables.items():
            if k == self.__tablename__:
                return v.__sizeof__()
        return metadata.tables.__sizeof__()

    def __repr__(self):
        return f"Expenses: (id={self.id}, expense={self.expense}, reason={self.reason}, user_id={self.user_id} created={self.created}, updated={self.updated})"


class Users(Base):
    __tablename__ = "users"

    id = Column(GUID, primary_key=True, default=uuid4, unique=True, nullable=False)
    name = Column(String(50), nullable=False, unique=False)
    email = Column(String(100), nullable=False, unique=True)
    password = Column(BINARY, nullable=True, unique=True)
    admin_id = Column(
        GUID,
        ForeignKey("admin_users.id", ondelete="CASCADE"),
        nullable=False,
    )
    created = Column(DateTime, default=datetime.datetime.now, nullable=False)
    updated = Column(DateTime, nullable=True)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    def table_size(self):
        for k, v in metadata.tables.items():
            if k == self.__tablename__:
                return v.__sizeof__()
        return metadata.tables.__sizeof__()

    def __repr__(self):
        return f"Users: (id={self.id}, name={self.name}, email={self.email}, password={self.password}, admin_id={self.admin_id}, created={self.created}, updated={self.updated})"
