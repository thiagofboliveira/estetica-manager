from typing import Literal

from pydantic import EmailStr, Field

from app.schemas.base import InputSchema, OutputSchema


class SignupAttributionInput(InputSchema):
    """De onde a pessoa chegou (medição de aquisição). Tudo opcional e curto:
    vem do navegador, então é só um rótulo de campanha, nunca dado pessoal.
    `extra="forbid"` barra chaves inventadas."""

    utm_source: str | None = Field(default=None, max_length=100)
    utm_medium: str | None = Field(default=None, max_length=100)
    utm_campaign: str | None = Field(default=None, max_length=150)
    utm_content: str | None = Field(default=None, max_length=150)
    utm_term: str | None = Field(default=None, max_length=150)
    # Só o domínio (ex.: "l.instagram.com"); o caminho é descartado no front.
    referrer: str | None = Field(default=None, max_length=255)
    # Primeira página do site que a pessoa abriu (ex.: "/", "/cadastro").
    landing_path: str | None = Field(default=None, max_length=255)


class SignupInput(InputSchema):
    """B-02: cadastro público. Mínimo de campos: a configuração da clínica
    fica no onboarding, não aqui. Sem senha, como no /system/setup (B-01):
    o Supabase manda um convite e a pessoa define a senha pelo link."""

    name: str = Field(min_length=2, max_length=255)
    clinic_name: str = Field(min_length=2, max_length=255)
    email: EmailStr
    # Validado no serviço (normalize_br_phone), para a mensagem dizer "WhatsApp".
    phone: str = Field(min_length=1, max_length=30)
    # O aceite é registrado com IP e user agent (G-10), igual ao do login.
    accepted_terms: Literal[True]
    attribution: SignupAttributionInput | None = None


class SignupOutput(OutputSchema):
    # A mesma resposta para e-mail novo e e-mail já cadastrado: não revela
    # quem tem conta (mesmo cuidado da recuperação de senha, B-05).
    status: Literal["invite_sent"] = "invite_sent"
    email: str
