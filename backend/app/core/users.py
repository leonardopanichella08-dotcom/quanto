"""Utenti e autenticazione: password con scrypt, blocco dopo errori ripetuti, token firmati con scadenza e revoca.

- Le password non si conservano mai: solo un hash scrypt con sale casuale (``scrypt$N$r$p$sale$hash``).
- 5 errori di fila bloccano l'account per 15 minuti (il blocco sta nel database: vale su tutte le istanze del server).
  Un utente inesistente costa lo stesso tempo di uno esistente e dà lo stesso messaggio (niente elenco degli account).
- Il token (JWT HS256) contiene utente, ruolo e ``tv`` (versione): cambiare password o disattivare l'utente lo invalida subito.
- Ruoli: USER (usa l'app) e MANAGER (tabelle ufficiali, gestione utenti). Il Quartier Generale è riservato in più al
  titolare (QUANTO_OWNER_EMAIL, vedi ``owner_email``/``is_owner``): un manager senza quell'indirizzo non lo vede.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from app.core import auth, events
from app.core.db import connect

ROLES = ("USER", "MANAGER")
MAX_FAILURES = 5
LOCK_MINUTES = 15
TOKEN_TTL_S = 8 * 3600
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2 ** 14, 8, 1
MIN_PASSWORD = 12
_EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,255}\.[^@\s]{2,}$")
_COMMON = {"password1234", "123456789012", "qwertyuiop12", "quanto123456", "administrator", "passwordpassword"}


class AuthFailed(Exception):
    """Credenziali non valide (messaggio volutamente generico)."""


class AccountLocked(Exception):
    def __init__(self, retry_after: int):
        super().__init__("Account bloccato")
        self.retry_after = retry_after


class AccessPending(Exception):
    """Password giusta, ma la richiesta di accesso non è ancora stata approvata."""


class AccessRejected(Exception):
    """Password giusta, ma la richiesta di accesso non è stata accettata."""


class UserError(ValueError):
    pass


# ------------------------------------------------------------------------------------------------ password
def check_password_policy(password: str, email: str = "") -> None:
    if len(password) < MIN_PASSWORD:
        raise UserError(f"La password deve avere almeno {MIN_PASSWORD} caratteri")
    if password.lower() in _COMMON or len(set(password)) < 5:
        raise UserError("Password troppo semplice: scegline una meno prevedibile")
    local = email.split("@")[0].lower()
    if local and len(local) >= 4 and local in password.lower():
        raise UserError("La password non deve contenere il nome dell'indirizzo e-mail")
    if not (re.search(r"[A-Za-z]", password) and re.search(r"[^A-Za-z]", password)):
        raise UserError("Usa lettere e almeno un numero o un simbolo")


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    h = hashlib.scrypt(password.encode(), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P, dklen=32, maxmem=64 * 1024 * 1024)
    b = lambda x: base64.b64encode(x).decode()
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${b(salt)}${b(h)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, h = stored.split("$")
        got = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p), dklen=32, maxmem=64 * 1024 * 1024)
        return hmac.compare_digest(got, base64.b64decode(h))
    except (ValueError, TypeError):
        return False


_DUMMY = None


def _dummy_hash() -> str:
    global _DUMMY
    if _DUMMY is None:
        _DUMMY = hash_password(secrets.token_urlsafe(16))
    return _DUMMY


# ------------------------------------------------------------------------------------------------ archivio utenti
def owner_email() -> str:
    """L'unico indirizzo che può entrare nel Quartier Generale, se configurato (QUANTO_OWNER_EMAIL).

    Senza questa variabile (sviluppo locale) l'accesso torna al solo ruolo MANAGER, per non rompere i test
    e l'uso locale: la restrizione a un singolo titolare è pensata per la produzione.
    """
    return os.getenv("QUANTO_OWNER_EMAIL", "").strip().lower()


def is_owner(email: str) -> bool:
    owner = owner_email()
    return bool(owner) and (email or "").strip().lower() == owner


def _public(r) -> Dict[str, Any]:
    return {"id": r["id"], "email": r["email"], "name": r["name"], "role": r["role"], "active": r["active"], "created_at": r["created_at"],
            "last_login_at": r["last_login_at"], "locked": bool(r["locked_until"] and r["locked_until"] > events.now_iso()),
            "is_owner": is_owner(r["email"]), "studio_name": r["studio_name"], "studio_vat": r["studio_vat"], "phone": r["phone"], "job_title": r["job_title"],
            "tutorial_seen_at": r["tutorial_seen_at"]}


def _norm_email(email: str) -> str:
    e = (email or "").strip().lower()
    if not _EMAIL.match(e):
        raise UserError("Indirizzo e-mail non valido")
    return e


def create_user(email: str, name: str, password: str, role: str = "USER", actor: str = "system", active: bool = True) -> Dict[str, Any]:
    email = _norm_email(email)
    if role not in ROLES:
        raise UserError("Ruolo sconosciuto")
    if not (name or "").strip():
        raise UserError("Indica il nome")
    check_password_policy(password, email)
    with connect() as conn:
        if conn.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
            raise UserError("Esiste già un utente con questo indirizzo")
        row = conn.execute("INSERT INTO users (email, name, password_hash, role, active, token_version, failed_logins, created_at) VALUES (?,?,?,?,?,1,0,?) RETURNING *",
                           (email, name.strip()[:120], hash_password(password), role, active, events.now_iso())).fetchone()
    if active:                                                          # una richiesta di accesso lascia la sua traccia (access.request), non questa
        events.record("users.create", f"Utente {email} creato ({role})", actor=actor)
    return _public(row)


def list_users() -> List[Dict[str, Any]]:
    with connect() as conn:
        return [_public(r) for r in conn.execute("SELECT * FROM users ORDER BY email").fetchall()]


def get(user_id: int) -> Optional[Dict[str, Any]]:
    with connect() as conn:
        r = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    return dict(r) if r else None


def count_users(role: Optional[str] = None) -> int:
    with connect() as conn:
        if role:
            return conn.execute("SELECT COUNT(*) n FROM users WHERE role=? AND active", (role,)).fetchone()["n"]
        return conn.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]


def _managers_left(conn, excluding: int) -> int:
    return conn.execute("SELECT COUNT(*) n FROM users WHERE role='MANAGER' AND active AND id<>?", (excluding,)).fetchone()["n"]


def update_user(user_id: int, actor: str, role: Optional[str] = None, active: Optional[bool] = None, name: Optional[str] = None,
                new_password: Optional[str] = None, unlock: bool = False) -> Dict[str, Any]:
    with connect() as conn:
        r = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if r is None:
            raise KeyError(user_id)
        if (role and role != "MANAGER" or active is False) and r["role"] == "MANAGER" and r["active"] and _managers_left(conn, user_id) == 0:
            raise UserError("Deve restare almeno un manager attivo")
        if active and not r["active"] and conn.execute("SELECT 1 FROM access_requests WHERE user_id=? AND status='PENDING'", (user_id,)).fetchone():
            raise UserError("Questa è una richiesta di accesso: approvala dalla sezione Accessi, scegliendo il livello")
        sets, params = [], []
        if role is not None:
            if role not in ROLES:
                raise UserError("Ruolo sconosciuto")
            sets.append("role=?"); params.append(role)
        if active is not None:
            sets.append("active=?"); params.append(active)
        if name is not None:
            sets.append("name=?"); params.append(name.strip()[:120])
        if new_password is not None:
            check_password_policy(new_password, r["email"])
            sets += ["password_hash=?", "failed_logins=0", "locked_until=NULL"]; params.append(hash_password(new_password))
        if unlock:
            sets += ["failed_logins=0", "locked_until=NULL"]
        if role is not None or active is not None or new_password is not None:
            sets.append("token_version=token_version+1")             # i token già emessi non valgono più
        if sets:
            conn.execute(f"UPDATE users SET {', '.join(sets)} WHERE id=?", (*params, user_id))
        out = _public(conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone())
    events.record("users.update", f"Utente {out['email']} aggiornato", actor=actor, details={"role": role, "active": active, "password_reset": new_password is not None})
    return out


def change_password(user_id: int, current: str, new: str) -> None:
    with connect() as conn:
        r = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if r is None or not verify_password(current, r["password_hash"]):
            raise AuthFailed()
        check_password_policy(new, r["email"])
        conn.execute("UPDATE users SET password_hash=?, token_version=token_version+1 WHERE id=?", (hash_password(new), user_id))
    events.record("users.password", f"Password cambiata da {r['email']}", actor=f"user:{r['email']}")


# ------------------------------------------------------------------------------------------------ profilo, sicurezza e dati dell'account
_PHONE = re.compile(r"^[+0-9 ()./-]{6,25}$")


MAX_LOGO_CHARS = 400_000


def logo_bytes(data_url: str) -> Optional[bytes]:
    """Il logo salvato (data URL PNG o JPEG) come immagine; None se non c'è."""
    import base64
    m = re.fullmatch(r"data:image/(?:png|jpeg);base64,([A-Za-z0-9+/=]+)", data_url or "")
    return base64.b64decode(m.group(1)) if m else None


def _check_logo(data_url: str) -> str:
    """Vuoto = togli il logo. Si apre davvero l'immagine: il PDF del cliente non deve rompersi per un file sbagliato."""
    import io
    if not data_url:
        return ""
    try:
        if len(data_url) > MAX_LOGO_CHARS:
            raise ValueError
        from PIL import Image
        img = Image.open(io.BytesIO(logo_bytes(data_url) or b""))
        if img.format not in ("PNG", "JPEG") or max(img.size) > 4000:
            raise ValueError
        img.load()
    except Exception:
        raise UserError("Logo non valido: serve un'immagine PNG o JPG fino a 290 KB") from None
    return data_url


def update_profile(user_id: int, name: Optional[str] = None, studio_name: Optional[str] = None, studio_vat: Optional[str] = None, phone: Optional[str] = None,
                   job_title: Optional[str] = None, studio_logo: Optional[str] = None) -> Dict[str, Any]:
    """I dati dello studio che l'utente può cambiare da solo (l'e-mail e il ruolo no)."""
    sets, params = [], []
    if name is not None:
        if not name.strip():
            raise UserError("Indica il nome")
        sets.append("name=?"); params.append(name.strip()[:120])
    if studio_name is not None:
        sets.append("studio_name=?"); params.append(studio_name.strip()[:160])
    if studio_vat is not None:
        v = re.sub(r"\s|^IT", "", studio_vat.upper())
        if v and not re.fullmatch(r"\d{11}", v):
            raise UserError("La partita IVA ha 11 cifre")
        sets.append("studio_vat=?"); params.append(v)
    if phone is not None:
        if phone.strip() and not _PHONE.match(phone.strip()):
            raise UserError("Numero di telefono non valido")
        sets.append("phone=?"); params.append(phone.strip())
    if job_title is not None:
        sets.append("job_title=?"); params.append(job_title.strip()[:80])
    if studio_logo is not None:
        sets.append("studio_logo=?"); params.append(_check_logo(studio_logo))
    with connect() as conn:
        if sets:
            conn.execute(f"UPDATE users SET {', '.join(sets)} WHERE id=?", (*params, user_id))
        r = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if r is None:
        raise KeyError(user_id)
    events.record("users.profile", "Dati del profilo aggiornati", actor=f"user:{r['email']}")
    return _public(r)


def revoke_sessions(user_id: int) -> None:
    """Esci da tutti i dispositivi: i token già emessi (anche questo) non valgono più."""
    with connect() as conn:
        r = conn.execute("UPDATE users SET token_version=token_version+1 WHERE id=? RETURNING email", (user_id,)).fetchone()
    if r:
        events.record("users.sessions", "Uscita da tutti i dispositivi", actor=f"user:{r['email']}")


def login_history(email: str, limit: int = 10) -> List[Dict[str, Any]]:
    return [{"ts": e["ts"], "status": e["status"], "summary": e["summary"]} for e in events.list_events(op="auth.login", actor=f"user:{email}", limit=limit)]


def export_data(user_id: int) -> Dict[str, Any]:
    """Tutti i dati dello studio in un solo file (portabilità): profilo, lavori con profilo e bilanci, template di budget, operazioni recenti. I file caricati si scaricano dai lavori."""
    from app.core import clients, company_profile as cp, template_learning as tl
    u = get(user_id)
    if u is None:
        raise KeyError(user_id)
    owner = f"user:{u['email']}"
    jobs = []
    for c in clients.list_clients(owner):
        ov = cp.overview(clients.scope(owner, c["id"]))
        jobs.append({"id": c["id"], "name": c["name"], "note": c["note"], "created_at": c["created_at"], "profile": {f["key"]: f["value"] for f in ov["fields"] if f["value"] is not None},
                     "financials": ov["financials"], "documents": c["documents"]})
    return {"exported_at": events.now_iso(), "account": {k: u[k] for k in ("email", "name", "role", "created_at", "last_login_at", "studio_name", "studio_vat", "phone", "job_title")},
            "jobs": jobs, "budget_templates": tl.list_templates(owner), "recent_operations": events.list_events(actor=owner, limit=200)}


def delete_account(user_id: int, password: str, confirm_email: str) -> Dict[str, int]:
    """Elimina l'account con tutti i suoi lavori e template. Serve la password e riscrivere l'e-mail; il titolare e l'ultimo manager non si eliminano da qui."""
    from app.core import clients
    from app.core.fonte_c import service as fonte_c
    with connect() as conn:
        r = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if r is None:
            raise KeyError(user_id)
        if not verify_password(password or "", r["password_hash"]):
            raise AuthFailed()
        if (confirm_email or "").strip().lower() != r["email"]:
            raise UserError("Per eliminare l'account riscrivi la tua e-mail")
        if is_owner(r["email"]):
            raise UserError("L'account del titolare non si elimina da qui")
        if r["role"] == "MANAGER" and _managers_left(conn, user_id) == 0:
            raise UserError("Deve restare almeno un manager attivo")
    owner = f"user:{r['email']}"
    n_jobs = 0
    for c in clients.list_clients(owner):
        clients.delete_client(owner, c["id"], c["name"], force=True)
        n_jobs += 1
    # ciò che è stato fatto senza scegliere un cliente («Lo studio») sta sotto l'account stesso: documenti, profilo, bilanci, modello e scelte salvate
    for d in fonte_c.list_documents(owner):
        fonte_c.delete(d["id"], owner)
    gone = f"account eliminato n. {user_id}"
    with connect() as conn:
        for table in ("company_profiles", "company_financials", "forecast_templates"):
            conn.execute(f"DELETE FROM {table} WHERE owner=?", (owner,))
        conn.execute("DELETE FROM client_state WHERE scope=?", (owner,))
        n_tpl = conn.execute("DELETE FROM budget_templates WHERE owner=?", (owner,)).rowcount
        conn.execute("DELETE FROM clients WHERE owner=?", (owner,))
        conn.execute("DELETE FROM users WHERE id=?", (user_id,))
        # il diario resta (serve a capire cosa è successo e quando), ma senza più l'e-mail: al suo posto un numero che non riporta alla persona
        conn.execute("UPDATE events SET actor=replace(actor, ?, ?), summary=replace(summary, ?, ?), details=replace(details, ?, ?) WHERE strpos(actor, ?) > 0 OR strpos(summary, ?) > 0 OR strpos(details, ?) > 0",
                     (r["email"], gone) * 3 + (r["email"],) * 3)
        conn.execute("UPDATE token_ledger SET actor=replace(actor, ?, ?), note=replace(note, ?, ?) WHERE user_id=?", (r["email"], gone, r["email"], gone, user_id))
    events.record("users.delete", f"{gone[:1].upper()}{gone[1:]}", actor=gone, details={"jobs": n_jobs, "templates": n_tpl})
    return {"jobs": n_jobs, "templates": n_tpl}


# ------------------------------------------------------------------------------------------------ accesso
def bootstrap_admin() -> Optional[Dict[str, Any]]:
    """Primo manager, solo se non esiste nessun utente, da QUANTO_BOOTSTRAP_ADMIN_EMAIL / _PASSWORD (poi vanno tolte)."""
    email, pw = os.getenv("QUANTO_BOOTSTRAP_ADMIN_EMAIL", "").strip(), os.getenv("QUANTO_BOOTSTRAP_ADMIN_PASSWORD", "")
    if not email or not pw:
        return None
    with connect() as conn:
        if conn.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            return None
    return create_user(email, "Amministratore", pw, "MANAGER", actor="bootstrap")


def authenticate(email: str, password: str, client: str = "unknown") -> Dict[str, Any]:
    bootstrap_admin()
    email = (email or "").strip().lower()
    now = events.now_iso()
    with connect() as conn:
        r = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if r is None:
            verify_password(password, _dummy_hash())                   # stesso tempo di un utente vero
            events.record("auth.login", "Accesso negato: utente sconosciuto", status="DENIED", actor=f"ip:{client}")
            raise AuthFailed()
        if r["locked_until"] and r["locked_until"] > now:
            left = int((datetime.fromisoformat(r["locked_until"]) - datetime.fromisoformat(now)).total_seconds())
            raise AccountLocked(max(1, left))
        pw_ok = verify_password(password, r["password_hash"])
        ok = pw_ok and r["active"]
        gate = None                                                    # richiesta di accesso ancora aperta o rifiutata: non è una password sbagliata
        if pw_ok and not r["active"]:
            q = conn.execute("SELECT status FROM access_requests WHERE user_id=?", (r["id"],)).fetchone()
            gate = q["status"] if q and q["status"] in ("PENDING", "REJECTED") else None
    if gate == "PENDING":
        from app.core import access                                    # accesso libero: chi aspettava l'approvazione entra ora
        if access.open_signup() and access.release_pending(r["id"]):
            gate, ok = None, True
            with connect() as conn:
                r = conn.execute("SELECT * FROM users WHERE id=?", (r["id"],)).fetchone()
    with connect() as conn:
        if not ok and gate is None:
            failed = r["failed_logins"] + 1
            locked = (datetime.now(timezone.utc) + timedelta(minutes=LOCK_MINUTES)).isoformat(timespec="seconds") if failed >= MAX_FAILURES else None
            conn.execute("UPDATE users SET failed_logins=?, locked_until=? WHERE id=?", (0 if locked else failed, locked, r["id"]))
    if gate:
        events.record("auth.login", f"Accesso non ancora consentito a {email}: richiesta {'in attesa' if gate == 'PENDING' else 'rifiutata'}", status="DENIED", actor=f"ip:{client}")
        raise AccessPending() if gate == "PENDING" else AccessRejected()
    if not ok:
        events.record("auth.login", f"Accesso negato per {email}", status="DENIED", actor=f"ip:{client}")
        if failed >= MAX_FAILURES:
            raise AccountLocked(LOCK_MINUTES * 60)
        raise AuthFailed()
    with connect() as conn:
        conn.execute("UPDATE users SET failed_logins=0, locked_until=NULL, last_login_at=? WHERE id=?", (now, r["id"]))
    events.record("auth.login", f"Accesso di {email}", actor=f"user:{email}")
    return _public(r) | {"token_version": r["token_version"]}


# ------------------------------------------------------------------------------------------------ token
def issue_token(user: Dict[str, Any], now: Optional[float] = None) -> Dict[str, Any]:
    exp = int((now if now is not None else time.time()) + TOKEN_TTL_S)
    tok = auth.sign_claims({"sub": str(user["id"]), "typ": "user", "role": user["role"], "tv": user["token_version"], "exp": exp})
    return {"access_token": tok, "token_type": "Bearer", "expires_in": TOKEN_TTL_S}


def user_from_token(token: Optional[str], now: Optional[float] = None) -> Optional[Dict[str, Any]]:
    """L'utente del token se valido, non scaduto, attivo e con la versione giusta; altrimenti None."""
    claims = auth.verify_claims(token or "", now)
    if not claims or claims.get("typ") != "user":
        return None
    row = get(int(claims["sub"]))
    if row is None or not row["active"] or row["token_version"] != claims.get("tv"):
        return None
    return {"id": row["id"], "email": row["email"], "name": row["name"], "role": row["role"], "is_owner": is_owner(row["email"])}
