"""
Configura la conexión a PostgreSQL y la gestión de sesiones de SQLAlchemy.

Define el Engine principal, la fábrica de sesiones `SessionLocal`, la clase
base declarativa `Base` para los modelos ORM y la dependencia `get_db` que
inyecta una sesión por cada petición HTTP.
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, URL
from sqlalchemy.orm import DeclarativeBase, sessionmaker


load_dotenv(Path(__file__).resolve().parents[2] / ".env")


DATABASE_URL = URL.create(
    drivername="postgresql+psycopg",
    username=os.environ["POSTGRES_USER"],
    password=os.environ["POSTGRES_PASSWORD"],
    host=os.environ["POSTGRES_HOST"],
    port=int(os.environ["POSTGRES_PORT"]),
    database=os.environ["POSTGRES_DB"]
)


# pool_pre_ping verifica la validez de la conexión antes de usarla para evitar fallos por conexiones cerradas.
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True
)


# autoflush=False evita envíos implícitos a BD antes de tiempo; expire_on_commit=False
# permite seguir leyendo atributos de los modelos después de hacer commit sin recargar.
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False
)


class Base(DeclarativeBase):
    """Clase base declarativa de la que heredan todos los modelos ORM."""

    pass


def get_db():
    """Provee una sesión de base de datos por petición HTTP y garantiza su cierre.

    Yields:
        Session: Instancia activa de sesión SQLAlchemy conectada a PostgreSQL.
    """
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()