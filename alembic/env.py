import asyncio
from logging.config import fileConfig

from fastapi_storages.integrations.sqlalchemy import FileType
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

from app.config import settings
from app.db import Base
from app import models  # noqa: F401  (registers all models on Base.metadata)

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Read the DB URL from our own app settings (.env) instead of a static value
# hardcoded in alembic.ini.
config.set_main_option("sqlalchemy.url", settings.database_url)

target_metadata = Base.metadata

# SQLite's limited ALTER TABLE support means autogenerate needs Alembic's
# "batch mode" (recreate-table-under-the-hood) to work correctly. Only
# needed for SQLite — harmless to gate on the URL so a later switch to
# PostgreSQL doesn't carry this over unnecessarily.
USE_BATCH_MODE = settings.database_url.startswith("sqlite")


def render_item(type_, obj, autogen_context):
    """`FileType` wraps a storage object that isn't reproducible in a
    migration file (autogenerate would emit a bare, import-less
    `FileType()` call). Migrations only care about the actual DB column
    type, which is a plain string (`FileType.impl = Unicode`), so render
    it as `sa.String()` instead."""
    if type_ == "type" and isinstance(obj, FileType):
        autogen_context.imports.add("import sqlalchemy as sa")
        return "sa.String()"
    return False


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
        render_as_batch=USE_BATCH_MODE,
        render_item=render_item,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=USE_BATCH_MODE,
        render_item=render_item,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """In this scenario we need to create an Engine
    and associate a connection with the context.

    """

    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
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
