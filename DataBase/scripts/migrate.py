"""Apply pending migrations, adopting a schema created by ``create_all``.

Older deployments (and anyone who ran the service before Alembic existed) have
the tables but no ``alembic_version`` row. ``upgrade head`` would then fail with
"relation Users already exists". This module detects that state, aligns the
legacy columns with the current model (idempotent ``ALTER``s), stamps the
revision and only then upgrades. On an empty database it simply upgrades.
"""

from __future__ import annotations

import os
import sys

from alembic import command
from alembic.config import Config
from log.config import logger
from sqlalchemy import create_engine, inspect, text

HERE = os.path.dirname(os.path.abspath(__file__))
SERVICE_ROOT = os.path.dirname(HERE)

# Statements that bring a 0.x schema in line with models/users_model.py.
# Every statement is a no-op when the column already has the target definition.
ADOPTION_SQL = (
    'ALTER TABLE "Users" ALTER COLUMN user_id TYPE BIGINT',
    'ALTER TABLE "Users" ALTER COLUMN tag TYPE VARCHAR(64)',
    "UPDATE \"Users\" SET devices = '{}' WHERE devices IS NULL",
    'ALTER TABLE "Users" ALTER COLUMN devices SET NOT NULL',
    'UPDATE "Users" SET device_counter = 0 WHERE device_counter IS NULL',
    'ALTER TABLE "Users" ALTER COLUMN device_counter SET NOT NULL',
    'UPDATE "Users" SET active = true WHERE active IS NULL',
    'ALTER TABLE "Users" ALTER COLUMN active SET NOT NULL',
    'UPDATE "Users" SET create_time = now() WHERE create_time IS NULL',
    'ALTER TABLE "Users" ALTER COLUMN create_time SET NOT NULL',
    'ALTER TABLE "Devices" ALTER COLUMN title TYPE VARCHAR(120)',
    "UPDATE \"Devices\" SET description = '' WHERE description IS NULL",
    'ALTER TABLE "Devices" ALTER COLUMN description SET NOT NULL',
    'ALTER TABLE "Devices" ALTER COLUMN address TYPE VARCHAR(255)',
    'UPDATE "Devices" SET active = false WHERE active IS NULL',
    'ALTER TABLE "Devices" ALTER COLUMN active SET NOT NULL',
    'UPDATE "Devices" SET create_time = now() WHERE create_time IS NULL',
    'ALTER TABLE "Devices" ALTER COLUMN create_time SET NOT NULL',
)


def _adopt_legacy_schema(engine) -> None:
    with engine.begin() as connection:
        for statement in ADOPTION_SQL:
            connection.execute(text(statement))


def run() -> int:
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        logger.error("DATABASE_URL is not set; cannot migrate")
        return 2

    config = Config(os.path.join(SERVICE_ROOT, "alembic.ini"))
    config.set_main_option("script_location", os.path.join(SERVICE_ROOT, "migrations"))
    config.set_main_option("sqlalchemy.url", url)

    engine = create_engine(url, pool_pre_ping=True)
    tables = set(inspect(engine).get_table_names())
    has_schema = "Users" in tables
    has_version = "alembic_version" in tables

    if has_schema and not has_version:
        logger.warning("Legacy schema without alembic_version found; adopting it")
        try:
            _adopt_legacy_schema(engine)
        except Exception:
            logger.error("Could not adopt the legacy schema; fix it manually", exc_info=True)
            return 1
        command.stamp(config, "head")

    command.upgrade(config, "head")
    logger.info("Database is at head")
    return 0


if __name__ == "__main__":
    sys.exit(run())
