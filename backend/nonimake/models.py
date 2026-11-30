from datetime import date, datetime, timezone
from uuid import uuid4

from sqlalchemy import CheckConstraint, Date, DateTime, Float, ForeignKey, ForeignKeyConstraint, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Record:
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now, nullable=False)
    search_text: Mapped[str] = mapped_column(Text, default="", nullable=False)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('admin','operator','viewer')", name="ck_user_role"), {"sqlite_autoincrement": True})
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    display_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(16))
    active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Company(Base):
    __tablename__ = "company"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    demo: Mapped[bool] = mapped_column(default=False)


class BuildingGrant(Base):
    __tablename__ = "building_grants"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="CASCADE"), primary_key=True, index=True)


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class LoginAttempt(Base):
    __tablename__ = "login_attempts"
    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    count: Mapped[int]
    since: Mapped[datetime] = mapped_column(DateTime, index=True)


class Building(Record, Base):
    __tablename__ = "buildings"
    __table_args__ = (
        CheckConstraint("floors >= 1 AND floors <= 200", name="ck_building_floors"),
        CheckConstraint("status IN ('active','maintenance','inactive')", name="ck_building_status"),
        {"sqlite_autoincrement": True},
    )
    uid: Mapped[str] = mapped_column(String(32), default=lambda: uuid4().hex, unique=True)
    code: Mapped[str] = mapped_column(String(24), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    address: Mapped[str] = mapped_column(String(250))
    floors: Mapped[int]
    basements: Mapped[int] = mapped_column(default=0)
    project: Mapped[str | None] = mapped_column(String(120), index=True)
    zone: Mapped[str | None] = mapped_column(String(120))
    group_name: Mapped[str | None] = mapped_column(String(120), index=True)
    management: Mapped[str | None] = mapped_column(String(160))
    investor: Mapped[str | None] = mapped_column(String(160))
    image: Mapped[str | None] = mapped_column(Text, deferred=True)
    status: Mapped[str] = mapped_column(String(20), index=True)


class Unit(Record, Base):
    __tablename__ = "units"
    __table_args__ = (
        UniqueConstraint("building_id", "code", name="uq_unit_building_code"),
        UniqueConstraint("id", "building_id", name="uq_unit_building_reference"),
        CheckConstraint("floor >= -20 AND floor <= 200 AND area > 0 AND area <= 100000", name="ck_unit_dimensions"),
        CheckConstraint("status IN ('occupied','vacant','maintenance')", name="ck_unit_status"),
        {"sqlite_autoincrement": True},
    )
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="RESTRICT"), index=True)
    building: Mapped[Building] = relationship(lazy="joined")
    code: Mapped[str] = mapped_column(String(24))
    floor: Mapped[int]
    section: Mapped[str | None] = mapped_column(String(60))
    area: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(20), index=True)


class Resident(Record, Base):
    __tablename__ = "residents"
    __table_args__ = (
        UniqueConstraint("building_id", "code", name="uq_resident_building_code"),
        UniqueConstraint("id", "building_id", name="uq_resident_building_reference"),
        ForeignKeyConstraint(("unit_id", "building_id"), ("units.id", "units.building_id"),
                             name="fk_resident_unit_building", ondelete="RESTRICT"),
        CheckConstraint("kind IN ('owner','tenant','member')", name="ck_resident_kind"),
        CheckConstraint("status IN ('active','inactive')", name="ck_resident_status"),
        {"sqlite_autoincrement": True},
    )
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="RESTRICT"), index=True)
    code: Mapped[str] = mapped_column(String(24))
    unit_id: Mapped[int] = mapped_column(index=True)
    unit: Mapped[Unit] = relationship(lazy="joined")
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(160))
    kind: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(20), index=True)


class Vehicle(Record, Base):
    __tablename__ = "vehicles"
    __table_args__ = (
        UniqueConstraint("building_id", "plate_key", name="uq_vehicle_building_plate"),
        ForeignKeyConstraint(("resident_id", "building_id"), ("residents.id", "residents.building_id"),
                             name="fk_vehicle_resident_building", ondelete="RESTRICT"),
        CheckConstraint("kind IN ('car','motorbike','bicycle','other')", name="ck_vehicle_kind"),
        CheckConstraint("status IN ('active','inactive')", name="ck_vehicle_status"),
        {"sqlite_autoincrement": True},
    )
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="RESTRICT"), index=True)
    resident_id: Mapped[int] = mapped_column(index=True)
    resident: Mapped[Resident] = relationship(lazy="joined")
    plate: Mapped[str] = mapped_column(String(24))
    plate_key: Mapped[str] = mapped_column(String(24))
    kind: Mapped[str] = mapped_column(String(16))
    color: Mapped[str | None] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(20), index=True)


class Task(Record, Base):
    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint("priority IN ('high','normal','low')", name="ck_task_priority"),
        CheckConstraint("status IN ('open','doing','done','cancelled')", name="ck_task_status"),
        CheckConstraint("(status = 'done' AND completed_on IS NOT NULL) OR "
                        "(status != 'done' AND completed_on IS NULL)", name="ck_task_completion"),
        {"sqlite_autoincrement": True},
    )
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id", ondelete="RESTRICT"), index=True)
    building: Mapped[Building] = relationship(lazy="joined")
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str | None] = mapped_column(Text)
    assignee: Mapped[str | None] = mapped_column(String(120))
    due_date: Mapped[date] = mapped_column(Date, index=True)
    priority: Mapped[str] = mapped_column(String(12), index=True)
    status: Mapped[str] = mapped_column(String(20), index=True)
    completed_on: Mapped[date | None] = mapped_column(Date, index=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = {"sqlite_autoincrement": True}
    id: Mapped[int] = mapped_column(primary_key=True)
    event_key: Mapped[str] = mapped_column(String(32), default=lambda: uuid4().hex, unique=True)
    building_id: Mapped[int | None] = mapped_column(Integer, index=True)
    building_uid: Mapped[str | None] = mapped_column(String(32), index=True)
    actor: Mapped[str] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(24))
    entity: Mapped[str] = mapped_column(String(24))
    record_id: Mapped[int | None] = mapped_column(Integer)
    label: Mapped[str] = mapped_column(String(180))
    fields: Mapped[str] = mapped_column(String(400), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)
