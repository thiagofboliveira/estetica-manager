from typing import Literal

from pydantic import EmailStr, Field

from app.schemas.base import InputSchema, OutputSchema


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


class SignupOutput(OutputSchema):
    # A mesma resposta para e-mail novo e e-mail já cadastrado: não revela
    # quem tem conta (mesmo cuidado da recuperação de senha, B-05).
    status: Literal["invite_sent"] = "invite_sent"
    email: str
