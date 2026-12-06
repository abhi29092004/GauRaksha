import os

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./cattle_farm.db")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},  # needed for SQLite
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

TENANT_TABLES = (
    "cattle",
    "health_records",
    "vet_consultations",
    "milk_tests",
    "finance_records",
    "buyers",
    "demo_sample_seeds",
    "demo_sample_expansions",
)


def migrate_tenant_schema(bind=engine):
    """Add nullable tenant ownership while leaving legacy rows unassigned."""
    if bind.dialect.name != "sqlite":
        raise RuntimeError("The tenant migration currently supports SQLite only.")

    tables = set(inspect(bind).get_table_names())
    with bind.connect() as connection:
        cattle_info = inspect(connection).get_columns("cattle") if "cattle" in tables else []
        cattle_columns = {column["name"] for column in cattle_info}
        created_at_info = next(
            (column for column in cattle_info if column["name"] == "created_at"),
            {},
        )
        needs_cattle_rebuild = (
            "cattle" in tables
            and (
                "farm_id" not in cattle_columns
                or created_at_info.get("default") is None
            )
        )
        if needs_cattle_rebuild:
            has_farm_id = "farm_id" in cattle_columns
            connection.rollback()
            raw_connection = connection.connection.driver_connection
            raw_connection.execute("PRAGMA foreign_keys=OFF")
            transaction = connection.begin()
            try:
                connection.exec_driver_sql(
                    """
                    CREATE TABLE cattle_new (
                        id INTEGER NOT NULL PRIMARY KEY,
                        tag_number VARCHAR NOT NULL,
                        name VARCHAR,
                        breed VARCHAR,
                        age_years FLOAT,
                        weight_kg FLOAT,
                        farm_node VARCHAR,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                        farm_id INTEGER REFERENCES farms(id),
                        CONSTRAINT uq_cattle_farm_tag UNIQUE (farm_id, tag_number)
                    )
                    """
                )
                farm_id_column = ", farm_id" if has_farm_id else ""
                farm_id_value = ", farm_id" if has_farm_id else ""
                connection.exec_driver_sql(f"""
                    INSERT INTO cattle_new (
                        id, tag_number, name, breed, age_years, weight_kg,
                        farm_node, created_at{farm_id_column}
                    )
                    SELECT id, tag_number, name, breed, age_years, weight_kg,
                           farm_node, created_at{farm_id_value}
                    FROM cattle
                """)
                connection.exec_driver_sql("DROP TABLE cattle")
                connection.exec_driver_sql("ALTER TABLE cattle_new RENAME TO cattle")
                connection.exec_driver_sql(
                    "CREATE INDEX IF NOT EXISTS ix_cattle_id ON cattle (id)"
                )
                connection.exec_driver_sql(
                    "CREATE INDEX IF NOT EXISTS ix_cattle_tag_number ON cattle (tag_number)"
                )
                transaction.commit()
            except Exception:
                transaction.rollback()
                raise
            finally:
                raw_connection.execute("PRAGMA foreign_keys=ON")

    with bind.begin() as connection:
        existing_tables = set(inspect(connection).get_table_names())
        for table in TENANT_TABLES:
            if table not in existing_tables:
                continue
            columns = {
                column["name"] for column in inspect(connection).get_columns(table)
            }
            if "farm_id" not in columns:
                connection.execute(
                    text(f'ALTER TABLE "{table}" ADD COLUMN farm_id INTEGER REFERENCES farms(id)')
                )
            connection.execute(
                text(f'CREATE INDEX IF NOT EXISTS "ix_{table}_farm_id" ON "{table}" (farm_id)')
            )


def get_db():
    """Dependency — yields a DB session, always closes it after use."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()