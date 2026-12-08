"""Endpoint OAuth 2.0 (client credentials) per l'integrazione con ERP/gestionali."""
import json
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import parse_qs

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.api.deps import require_auth, user_of
from app.core import access, auth, events, tokens, users

router = APIRouter()



@router.post("/token", summary="OAuth 2.0 client-credentials: restituisce un bearer token (1 ora)")
async def token(request: Request) -> dict:
    raw = (await request.body()).decode("utf-8", errors="replace")
    try:
        if "json" in request.headers.get("content-type", ""):
            data = json.loads(raw or "{}")
        else:  # application/x-www-form-urlencoded, come da RFC 6749
            data = {k: v[0] for k, v in parse_qs(raw).items()}
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Corpo della richiesta non valido") from None
    if data.get("grant_type") != "client_credentials":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={"error": "unsupported_grant_type"})
    try:
        if not auth.authenticate_client(str(data.get("client_id", "")), str(data.get("client_secret", ""))):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail={"error": "invalid_client"})
        token = auth.issue_token(str(data["client_id"]))
        events.record("auth.token", f"Token emesso a {data['client_id']}", actor=f"client:{data['client_id']}")
        return token
    except auth.AuthConfigError:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="OAuth non configurato sul server") from None


class LoginBody(BaseModel):
    email: str = Field(..., max_length=200)
    password: str = Field(..., min_length=1, max_length=200)


class RegisterBody(BaseModel):
    email: str = Field(..., max_length=200)
    name: str = Field(..., min_length=1, max_length=120)
    password: str = Field(..., min_length=1, max_length=200)
    studio_name: str = Field(default="", max_length=160)


class PasswordBody(BaseModel):
    current_password: str = Field(..., max_length=200)
    new_password: str = Field(..., max_length=200)


@router.post("/login", summary="Accesso con e-mail e password: restituisce il token dell'utente (8 ore)")
def login(body: LoginBody, request: Request) -> dict:
    client = request.client.host if request.client else "unknown"
    try:
        user = users.authenticate(body.email, body.password, client)
        token = users.issue_token(user)
    except users.AuthFailed:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="E-mail o password non corrette") from None
    except users.AccountLocked as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=f"Troppi tentativi: account bloccato, riprova tra {exc.retry_after // 60 + 1} minuti",
                            headers={"Retry-After": str(exc.retry_after)}) from exc
    except users.AccessPending:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="La tua richiesta di accesso è in attesa di approvazione. Ti scriviamo all'indirizzo che hai indicato appena è approvata.") from None
    except users.AccessRejected:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="La tua richiesta di accesso non è stata accettata. Per informazioni rispondi all'e-mail che ti abbiamo scritto.") from None
    except users.UserError as exc:                       # bootstrap con password debole
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except auth.AuthConfigError:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Autenticazione non configurata sul server (QUANTO_JWT_SECRET)") from None
    return {**token, "user": {k: user[k] for k in ("id", "email", "name", "role", "is_owner")}}


@router.post("/register", summary="Richiesta di accesso: crea un account non attivo e una richiesta per il Quartier Generale; si entra quando il titolare approva")
def register(body: RegisterBody) -> dict:
    try:
        req = access.request_access(body.email, body.name, body.password, body.studio_name)
    except (users.UserError, access.AccessError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    return {"pending": True, "email": req["email"], "message": "Richiesta inviata. Ti scriviamo a questo indirizzo appena è approvata."}


@router.get("/me", dependencies=[Depends(require_auth)], summary="Chi sono")
def me(request: Request) -> dict:
    u = user_of(request)
    if u is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Accesso richiesto")
    return u


@router.get("/me/activity", dependencies=[Depends(require_auth)], summary="Le tue operazioni recenti")
def my_activity(request: Request, limit: int = 30) -> list:
    u = user_of(request)
    if u is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Accesso richiesto")
    return events.list_events(actor=f"user:{u['email']}", limit=limit)


@router.get("/me/credits", dependencies=[Depends(require_auth)], summary="Saldo dei token dello studio (compatibile con la vecchia anteprima dei crediti; il dettaglio è in /tokens)")
def my_credits(request: Request) -> dict:
    u = user_of(request)
    if u is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Accesso richiesto")
    o = tokens.overview(u)
    limit = max(o["monthly"], o["balance"], 1)
    return {"plan": "Piano Studio · prova gratuita", "limit": limit, "used": max(0, limit - max(o["balance"], 0)), "remaining": o["balance"], "pct_remaining": round(max(0, min(100, o["balance"] / limit * 100))),
            "renews_at": o["next_grant"], "days_until_renewal": o["days_until_grant"], "exempt": o["exempt"], "low": o["low"], "empty": o["empty"], "monthly": o["monthly"]}


class ProfileBody(BaseModel):
    name: Optional[str] = Field(default=None, max_length=120)
    studio_name: Optional[str] = Field(default=None, max_length=160)
    studio_vat: Optional[str] = Field(default=None, max_length=20)
    phone: Optional[str] = Field(default=None, max_length=25)
    job_title: Optional[str] = Field(default=None, max_length=80)
    studio_logo: Optional[str] = Field(default=None, max_length=users.MAX_LOGO_CHARS)


class DeleteBody(BaseModel):
    password: str = Field(..., max_length=200)
    confirm_email: str = Field(..., max_length=200)


def _me_row(request: Request) -> dict:
    u = user_of(request)
    if u is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Accesso richiesto")
    row = users.get(u["id"])
    if row is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Accesso richiesto")
    return row


@router.get("/me/profile", dependencies=[Depends(require_auth)], summary="Il mio profilo completo: dati dello studio, sicurezza e ultimi accessi")
def my_profile(request: Request) -> dict:
    row = _me_row(request)
    return {"profile": {**users._public(row), "studio_logo": row["studio_logo"]}, "logins": users.login_history(row["email"], 10), "password_policy": "Almeno 12 caratteri, con lettere e numeri, diversa dall'e-mail."}


@router.patch("/me", dependencies=[Depends(require_auth)], summary="Aggiorna i dati del mio profilo (nome, studio, partita IVA, telefono, ruolo)")
def update_me(body: ProfileBody, request: Request) -> dict:
    row = _me_row(request)
    try:
        out = users.update_profile(row["id"], **body.model_dump())
        return {**out, "studio_logo": users.get(row["id"])["studio_logo"]}
    except users.UserError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.post("/me/sign-out-everywhere", dependencies=[Depends(require_auth)], summary="Esci da tutti i dispositivi: i token già emessi decadono")
def sign_out_everywhere(request: Request) -> dict:
    users.revoke_sessions(_me_row(request)["id"])
    return {"revoked": True}


@router.get("/me/export", dependencies=[Depends(require_auth)], summary="Scarica tutti i dati del mio studio in un file")
def export_me(request: Request) -> dict:
    return users.export_data(_me_row(request)["id"])


@router.delete("/me", dependencies=[Depends(require_auth)], summary="Elimina il mio account con lavori e template (password e e-mail per confermare)")
def delete_me(body: DeleteBody, request: Request) -> dict:
    row = _me_row(request)
    try:
        return {"deleted": users.delete_account(row["id"], body.password, body.confirm_email)}
    except users.AuthFailed:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Password non corretta") from None
    except users.UserError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.post("/change-password", dependencies=[Depends(require_auth)], summary="Cambia la tua password (tutti i token già emessi decadono)")
def change_password(body: PasswordBody, request: Request) -> dict:
    u = user_of(request)
    if u is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Accesso richiesto")
    try:
        users.change_password(u["id"], body.current_password, body.new_password)
    except users.AuthFailed:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Password attuale non corretta") from None
    except users.UserError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    return {"changed": True}
