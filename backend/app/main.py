import uuid
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import auth, expansion, health, legal, me, models, operational, planning, platform, simulations, tenant_admin
from app.core.config import get_settings
from app.core.logging import configure_logging, request_id_ctx, tenant_id_ctx, user_id_ctx

settings = get_settings()
configure_logging(settings.log_level)

app = FastAPI(
    title="Wars Lab — Plataforma Universal de Jornadas e Escalas",
    version="0.1.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    rid = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request_id_ctx.set(rid)
    tenant_id_ctx.set(None)
    user_id_ctx.set(None)
    response = await call_next(request)
    response.headers["X-Request-ID"] = rid
    return response


API_PREFIX = "/api/v1"
app.include_router(health.router, prefix=API_PREFIX)
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(me.router, prefix=API_PREFIX)
app.include_router(platform.router, prefix=API_PREFIX)
app.include_router(tenant_admin.router, prefix=API_PREFIX)
app.include_router(simulations.router, prefix=API_PREFIX)
app.include_router(models.router, prefix=API_PREFIX)
app.include_router(legal.router, prefix=API_PREFIX)
app.include_router(operational.router, prefix=API_PREFIX)
app.include_router(planning.router, prefix=API_PREFIX)
app.include_router(expansion.router, prefix=API_PREFIX)
