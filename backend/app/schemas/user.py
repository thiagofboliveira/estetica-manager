from datetime import UTC, datetime
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import EmailStr, Field, computed_field, field_validator

from app.schemas.base import InputSchema, OutputSchema

CURRENT_TERMS_VERSION = "2026-09-v1"


class UserCreateInput(InputSchema):
    name: str = Field(min_length=1, max_length=255)
    email: EmailStr
    role: str = Field(
        default="user", pattern=r"^(superadmin|admin|user|professional|receptionist)$"
    )
    is_superuser: bool = False
    clinic_id: UUID | None = None


class UserUpdateInput(InputSchema):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    email: EmailStr | None = None
    role: str | None = Field(
        default=None, pattern=r"^(superadmin|admin|user|professional|receptionist)$"
    )
    is_active: bool | None = None
    is_superuser: bool | None = None
    clinic_id: UUID | None = None


class TermsAcceptInput(InputSchema):
    terms_version: str = Field(default=CURRENT_TERMS_VERSION, max_length=32)


class PublicProfileUpdate(InputSchema):
    slug: str | None = Field(
        default=None, min_length=3, max_length=100, pattern=r"^[a-z0-9-]+$"
    )
    bio: str | None = Field(default=None, max_length=1000)
    avatar_url: str | None = Field(default=None, max_length=500)
    specialty: str | None = Field(default=None, max_length=120)
    # Portfólio (0043). Campo ausente = não mexe; null ou "" = apaga a seção.
    practicing_since: int | None = Field(default=None, ge=1950)
    credentials: str | None = Field(default=None, max_length=1500)
    service_area: str | None = Field(default=None, max_length=160)
    reviews_url: str | None = Field(default=None, max_length=500)

    @field_validator("practicing_since")
    @classmethod
    def _ano_nao_futuro(cls, v: int | None) -> int | None:
        if v is not None and v > datetime.now(UTC).year:
            raise ValueError("O ano em que começou a atuar não pode estar no futuro.")
        return v

    @field_validator("reviews_url")
    @classmethod
    def _so_https(cls, v: str | None) -> str | None:
        # Vira um link clicável na página pública: só https, nunca javascript: ou data:
        if v is None or not v.strip():
            return v
        parts = urlsplit(v.strip())
        if parts.scheme != "https" or not parts.netloc:
            raise ValueError("O link das avaliações precisa começar com https://")
        return v.strip()


class UserOutput(OutputSchema):
    id: UUID
    clinic_id: UUID | None = None
    clinic_name: str | None = None
    name: str
    email: str
    role: str
    is_superuser: bool
    is_active: bool
    slug: str | None = None
    bio: str | None = None
    avatar_url: str | None = None
    specialty: str | None = None
    practicing_since: int | None = None
    credentials: str | None = None
    service_area: str | None = None
    reviews_url: str | None = None
    terms_accepted_at: datetime | None = None
    terms_version: str | None = None
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def terms_accepted(self) -> bool:
        return bool(
            self.terms_accepted_at is not None
            and self.terms_version == CURRENT_TERMS_VERSION
        )
