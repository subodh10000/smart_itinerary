from __future__ import annotations

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from neptou_api import auth as admin_auth
from neptou_api.routers import (
    chat,
    health,
    map_search,
    optimize,
    places,
    recommendations,
    search,
    admin_auth as admin_auth_router,
    admin_divisions,
    admin_emergency_contacts,
    admin_foods,
    admin_places,
)

load_dotenv()


def create_app() -> FastAPI:
    admin_auth.init_admin_table()
    admin_foods.init_foods_table()
    admin_emergency_contacts.init_emergency_contacts_table()

    app = FastAPI(title="Neptou AI Backend (Anthropic)", version="1.0.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(places.router)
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
