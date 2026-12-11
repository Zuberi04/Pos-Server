import signal
import logging
from os import kill, getpid
from fastapi import HTTPException, status, Request
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.background import BackgroundTask
from database.config import create_db, text, create_db_engine
from database.models import Base
from io_services.events import s_app, app


from utils.gen_pwd import genpwd

# ============App init================


logger = logging.getLogger("security")


@app.get("/", response_class=HTMLResponse)
async def homepage():
    return "<!doctype html><html><head><title>Archie's POS</title></head><body><h1>Archie's POS server is online.</h1></body></html>"


@app.api_route("/", methods=["GET", "HEAD"])
async def health_check():
    return {"status": "okay"}


@app.on_event("startup")
async def server_init():
    print("App booting app...get it?")
    return await initialize_app()


@app.on_event("shutdown")
async def shut_down_services():
    async with create_db() as db:
        await db.close()
        return print("App shutting down after success closing db connection!!")


async def initialize_app(flag: str = "start"):
    await genpwd.gen_next_pwd_l()
    """try:
        from setup import update_reqs

        update_reqs.audit_installed_pkgs()
    except Exception as exc:
        print(f"Failed to update requirements.txt with error:\n {exc}")"""
    async with create_db() as db:
        r = await db.execute(text("SELECT 1"))
        print(f"Test db-conn: {r.scalar()} ")
        """engine = await create_db_engine()
        async with engine[0].connect() as con:
            await con.run_sync(Base.metadata.drop_all)
            await con.run_sync(Base.metadata.create_all)"""
        return await db.close()


def emergeny_halt():
    """Triggers clean ASGI shutdown via OS signal"""
    logger.critical("SYSTEM HALTED SCRIPT RECONSTRUCTION TRIGGERED")
    kill(getpid(), signal.SIGTERM)


@app.post("/report_breach")
async def report_attack():
    logger.error("Active attack vendor detected! Initiating emergency lock down")
    BackgroundTask(emergeny_halt)

    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="system undergoing critical isolation.",
        headers={"Retry-After": "3600"},
    )


from sqlalchemy.exc import OperationalError


@app.exception_handler(OperationalError)
async def panic_handler(request: Request, exc: OperationalError):
    print(f"Critical db engine failure with error: \n {exc}")
    kill(getpid(), signal.SIGTERM)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "Database unvailable. Service isolating till fix is achieved"
        },
        headers=request.headers,
    )
