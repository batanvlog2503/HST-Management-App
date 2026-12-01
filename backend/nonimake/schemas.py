import base64
import binascii
import re
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from pydantic_core import PydanticCustomError

Code = Annotated[str, StringConstraints(to_upper=True, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,23}$")]
Username = Annotated[str, StringConstraints(to_lower=True, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{2,63}$")]
Role = Literal["admin", "operator", "viewer"]
Name = Annotated[str, Field(min_length=1, max_length=120)]
Password = Annotated[str, Field(min_length=12, max_length=128)]
Plate = Annotated[str, StringConstraints(to_upper=True, pattern=r"^[A-Za-z0-9][A-Za-z0-9 .-]{1,23}$")]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @field_validator("*", mode="before")
    @classmethod
    def plain_text(cls, value):
        if isinstance(value, str) and any(ord(c) < 32 and c not in "\n\r\t" for c in value):
            raise PydanticCustomError("invalid_text", "Dữ liệu chứa ký tự điều khiển.")
        return value


class Account(Input):
    username: Username
    display_name: Name
    role: Role
    active: bool = True
    building_ids: list[Annotated[int, Field(gt=0, le=2147483647)]] = Field(default_factory=list, max_length=10000)
    password: Password | None = None

    @field_validator("password", mode="wrap")
    @classmethod
    def preserve_password(cls, value, handler):
        if value is None:
            return None
        if not isinstance(value, str) or not 12 <= len(value) <= 128:
            raise PydanticCustomError("password_length", "Mật khẩu cần từ 12 đến 128 ký tự.")
        return value


class Setup(Input):
    username: Username
    display_name: Name
    password: Password
    company_name: Name

    @field_validator("password", mode="wrap")
    @classmethod
    def preserve_password(cls, value, handler):
        result = Account.preserve_password(value, handler)
        if result is None:
            raise PydanticCustomError("password_required", "Vui lòng nhập mật khẩu.")
        return result


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: Annotated[str, Field(min_length=1, max_length=64)]
    password: Annotated[str, Field(min_length=1, max_length=128)]


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: Annotated[str, Field(min_length=1, max_length=128)]
    new_password: Password


class BuildingIn(Input):
    code: Code
    name: Name
    address: Annotated[str, Field(min_length=1, max_length=250)]
    floors: Annotated[int, Field(ge=1, le=200)]
    basements: Annotated[int, Field(ge=0, le=20)] = 0
    project: Annotated[str, Field(max_length=120)] | None = None
    zone: Annotated[str, Field(max_length=120)] | None = None
    group_name: Annotated[str, Field(max_length=120)] | None = None
    management: Annotated[str, Field(max_length=160)] | None = None
    investor: Annotated[str, Field(max_length=160)] | None = None
    image: Annotated[str, Field(max_length=360000)] | None = None

    @field_validator("image")
    @classmethod
    def local_image(cls, value):
        if not value:
            return None
        mime, separator, encoded = value.partition(";base64,")
        signatures = {"data:image/jpeg": b"\xff\xd8\xff", "data:image/png": b"\x89PNG\r\n\x1a\n"}
        try:
            if separator and mime in signatures and base64.b64decode(encoded, validate=True).startswith(signatures[mime]):
                return value
        except binascii.Error:
            pass
        raise PydanticCustomError("image", "Chọn ảnh PNG hoặc JPEG dung lượng tối đa 260 KB.")

    status: Literal["active", "maintenance", "inactive"]


class UnitIn(Input):
    building_id: Annotated[int, Field(gt=0, le=2147483647)]
    code: Code
    floor: Annotated[int, Field(ge=-20, le=200)]
    section: Annotated[str, Field(max_length=60)] | None = None
    area: Annotated[float, Field(gt=0, le=100000, allow_inf_nan=False)]
    status: Literal["occupied", "vacant", "maintenance"]


class ResidentIn(Input):
    code: Code
    unit_id: Annotated[int, Field(gt=0, le=2147483647)]
    name: Name
    phone: Annotated[str, Field(max_length=30)] | None = None
    email: Annotated[str, Field(max_length=160)] | None = None
    kind: Literal["owner", "tenant", "member"]
    status: Literal["active", "inactive"]

    @field_validator("email")
    @classmethod
    def validate_email(cls, value):
        if value and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise PydanticCustomError("email", "Email không đúng định dạng.")
        return value or None

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value):
        if value and not re.fullmatch(r"[0-9+(). \-]{3,30}", value):
            raise PydanticCustomError("phone", "Số điện thoại không đúng định dạng.")
        return value or None


class VehicleIn(Input):
    resident_id: Annotated[int, Field(gt=0, le=2147483647)]
    plate: Plate
    kind: Literal["car", "motorbike", "bicycle", "other"]
    color: Annotated[str, Field(max_length=60)] | None = None
    status: Literal["active", "inactive"]


class TaskIn(Input):
    building_id: Annotated[int, Field(gt=0, le=2147483647)]
    title: Annotated[str, Field(min_length=1, max_length=160)]
    description: Annotated[str, Field(max_length=3000)] | None = None
    assignee: Annotated[str, Field(max_length=120)] | None = None
    due_date: date
    priority: Literal["high", "normal", "low"]
    status: Literal["open", "doing", "done", "cancelled"]

    @field_validator("due_date")
    @classmethod
    def validate_date(cls, value):
        if not date(1900, 1, 1) <= value <= date(2200, 12, 31):
            raise PydanticCustomError("date_range", "Ngày phải nằm trong khoảng 1900–2200.")
        return value


class Restore(Input):
    filename: Annotated[str, Field(max_length=100)]
    password: Annotated[str, Field(min_length=1, max_length=128)]
    confirmation: Literal["PHỤC HỒI"]

    @field_validator("password", mode="wrap")
    @classmethod
    def preserve_password(cls, value, handler):
        if not isinstance(value, str) or not 1 <= len(value) <= 128:
            raise PydanticCustomError("password_required", "Vui lòng nhập mật khẩu.")
        return value
