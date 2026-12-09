from os import getenv

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import URL, text
from dotenv import load_dotenv

load_dotenv()


def collect_db_creds(creds: dict = {}):
    from utils.extras import clean_str, db_keys

    for k in db_keys:
        if k:
            creds[clean_str(k.split("_")[1])] = getenv(k, "")
    url = URL.create(
        "postgresql+asyncpg",
        username=creds["user"],
        password=creds["password"],
        host=creds["host"],
        database=creds["url"],
    )

    print(f"Postgres url: {url}")
    return url


async def create_db_engine():
    echo = getenv("SQL_ECHO", "false").lower() == "true"
    gres_url = getenv("GRES_URL", "")
    try:
        engine = create_async_engine(
            collect_db_creds() if not gres_url else gres_url,
            echo=echo,
            pool_size=20,
            max_overflow=10,
            pool_recycle=800,
            pool_pre_ping=True,
        )
        async with engine.connect() as con:
            print(f"Connected with value: {await con.execute(text('SELECT 1'))}")
        print(f"Created postgres engine with value: {engine}")
        return (engine, "postgres")
    except Exception as e:
        print(f"Postgres engine OFFLINE with error: \n {str(e)}")
        from pathlib import Path

        DB_DIR = Path(__file__).resolve().parent.parent / "pos_data"
        DB_DIR.mkdir(parents=True, exist_ok=True)
        DB_FILE = DB_DIR / getenv("DB_URL", "pos.db")
        return (
            create_async_engine(
                f"sqlite+aiosqlite:///{DB_FILE}",
                echo=echo,
            ),
            "sqlite",
        )


async def create_session():
    engine = await create_db_engine()
    return async_sessionmaker(
        bind=engine[0],
        class_=AsyncSession,
        autoflush=True,
        expire_on_commit=False,
    )


from contextlib import asynccontextmanager


@asynccontextmanager
async def create_db():
    session = await create_session()
    db: AsyncSession = session()
    try:
        yield db
        await db.commit()
    except Exception:
        await db.rollback()
        raise
    finally:
        await db.close()
