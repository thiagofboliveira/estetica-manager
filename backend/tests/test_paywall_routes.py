"""O paywall (require_active_subscription) só pode cobrir rotas autenticadas:
uma rota pública dentro de um router com paywall passaria a exigir login."""

from fastapi.routing import APIRoute

from app.api.deps import require_active_subscription
from app.core.security import get_current_professional_id
from app.main import app


def _walk(dep):
    yield dep.call
    for d in dep.dependencies:
        yield from _walk(d)


def test_nenhuma_rota_publica_tem_paywall():
    offenders = []
    for r in app.routes:
        if not isinstance(r, APIRoute):
            continue
        direct_calls = []
        has_paywall = False
        for d in r.dependant.dependencies:
            if d.call is require_active_subscription:
                has_paywall = True
            else:
                direct_calls += list(_walk(d))
        if has_paywall and get_current_professional_id not in direct_calls:
            offenders.append((sorted(r.methods), r.path))
    assert not offenders, f"rotas públicas com paywall: {offenders}"
