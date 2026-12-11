import asyncio
from json import load
from logging.config import fileConfig

from sqlalchemy import URL, pool, text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config, create_async_engine
from alembic import context
from os import getenv
from dotenv import load_dotenv

load_dotenv()
GRES_URL = getenv("GRES_URL", "")


async def get_db_url(flag: bool = False):
    if GRES_URL:
        print(f"Found gres url with value: {GRES_URL}")
        return GRES_URL
    from database.config import DB_URL, collect_db_creds

    return await resolve_url(collect_db_creds() if not flag else DB_URL)


async def resolve_url(url: str | URL):
    engine = create_async_engine(
        url=url,
        poolclass=pool.NullPool,
        connect_args=(
            {"ssl": "require"}
            if isinstance(url, str) and url.find("render") != -1
            else {}
        ),
    )
    try:
        print(f"Checking engine created from url: {url}")
        async with asyncio.timeout(2):
            async with engine.connect() as con:
                r = await con.execute(text("SELECT 1"))
                print(f"Resolved url engine {url} with output: {r.scalar()}")
                return url
    except Exception:
        return await get_db_url(True)
    finally:
        await engine.dispose()


# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

config.set_main_option("sqlalchemy.url", asyncio.run(get_db_url()))

# add your model's MetaData object here
# for 'autogenerate' support
# from myapp import mymodel
# target_metadata = mymodel.Base.metadata
from database.models import Base

target_metadata = Base.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """

    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    is_lite = config.get_main_option("sqlalchemy.url").find("postgres") == -1
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        render_as_batch=is_lite,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    is_ssl = config.get_main_option("sqlalchemy.url").find("render.com") != -1
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        connect_args={"ssl": "require"} if is_ssl else {},
    )
    async with connectable.connect() as connection:

        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""

    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
