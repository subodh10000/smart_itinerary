from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from neptou_api import config
from neptou_api import auth as admin_auth
from neptou_api.ratelimit import limiter
from neptou_api.routers import (
    airports,
    chat,
    divisions,
    foods,
    health,
    map_search,
    optimize,
    places,
    recommendations,
    routes,
    search,
    admin_auth as admin_auth_router,
    admin_divisions,
    admin_emergency_contacts,
    admin_foods,
    admin_places,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

# Browsers enforcing CORS only matter for the web admin/site; the iOS app
# sends no Origin header and is unaffected by this list.
ALLOWED_ORIGINS = [
    "https://neptou.github.io",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]


def create_app() -> FastAPI:
    config.validate_required_env()

    admin_auth.init_admin_table()
    admin_foods.init_foods_table()
    admin_emergency_contacts.init_emergency_contacts_table()

    app = FastAPI(title="Neptou AI Backend (Anthropic)", version="1.0.0")

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    app.include_router(health.router)
    app.include_router(places.router)
    app.include_router(airports.router)
    app.include_router(divisions.router)
    app.include_router(routes.router)
    app.include_router(foods.router)
    app.include_router(chat.router)
    app.include_router(recommendations.router)
    app.include_router(search.router)
    app.include_router(optimize.router)
    app.include_router(map_search.router)
    app.include_router(admin_auth_router.router)
    app.include_router(admin_divisions.router)
    app.include_router(admin_places.router)
    app.include_router(admin_foods.router)
    app.include_router(admin_emergency_contacts.router)

    return app


app = create_app()
