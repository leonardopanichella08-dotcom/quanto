from fastapi import APIRouter, Depends

from app.api.deps import require_auth
from app.api.endpoints import allocation, applications, auth, bandi, budget, cron, documents, fonte_b, fonte_c, hq, ingestion, marketing, newsletter, pattern, profile, registry, sources, templates, clients, tokens

api_router = APIRouter(prefix="/api/v2")
protected = [Depends(require_auth)]

api_router.include_router(auth.router, prefix="/auth", tags=["Autenticazione ERP (OAuth 2.0 / HMAC)"])
api_router.include_router(bandi.router, prefix="/bandi", tags=["Biblioteca dei bandi"], dependencies=protected)
api_router.include_router(sources.router, prefix="/sources", tags=["Fonti ufficiali dei bandi"], dependencies=protected)
api_router.include_router(fonte_b.router, prefix="/fonte-b", tags=["Fonte B - tabelle ufficiali versionate"], dependencies=protected)
api_router.include_router(fonte_c.router, prefix="/fonte-c", tags=["Fonte C - documenti del cliente"], dependencies=protected)
api_router.include_router(profile.router, prefix="/profile", tags=["Profilo aziendale, stima e bandi adatti"], dependencies=protected)
api_router.include_router(documents.router, prefix="/documents", tags=["Documenti di QUANTO, sempre aggiornati"], dependencies=protected)
api_router.include_router(cron.router, prefix="/cron", tags=["Lavori periodici"])
api_router.include_router(newsletter.router, prefix="/newsletter", tags=["Newsletter (pubblica, con consenso)"])
api_router.include_router(hq.router, prefix="/hq", tags=["Quartier Generale (codice manager)"])
api_router.include_router(marketing.router, prefix="/marketing", tags=["Marketing: LinkedIn, campagne, visite (Quartier Generale; track e callback pubblici)"])
api_router.include_router(budget.router, prefix="/budget", tags=["Missione Uno - Budget Validation"], dependencies=protected)
api_router.include_router(pattern.router, prefix="/pattern", tags=["Confronto con i budget vincenti"], dependencies=protected)
api_router.include_router(clients.router, prefix="/clients", tags=["Lavori dello studio (aziende clienti)"], dependencies=protected)
api_router.include_router(applications.router, tags=["Nuova impresa, candidatura e campagne"], dependencies=protected)
api_router.include_router(templates.router, prefix="/templates", tags=["Confronto: template di budget per nicchia e bando"], dependencies=protected)
api_router.include_router(tokens.router, prefix="/tokens", tags=["Token dello studio"], dependencies=protected)
api_router.include_router(allocation.router, prefix="/allocation", tags=["Missione Due - Annual Allocation"], dependencies=protected)
api_router.include_router(ingestion.router, prefix="/ingestion", tags=["Ingestion Fonte A"], dependencies=protected)
# registro: register protetto per singolo endpoint; le verifiche dell'Auditor Portal restano pubbliche
api_router.include_router(registry.router, prefix="/registry", tags=["Registro di asseverazione / Auditor Portal"])
