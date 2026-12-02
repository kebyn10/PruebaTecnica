"""
Script CLI interactivo para aprovisionar el usuario administrador inicial.

Permite crear una cuenta con rol `UserRole.ADMIN` directamente en PostgreSQL
reutilizando los esquemas de validación Pydantic (`UserCreate`) y el hashing
Argon2 de `app.core.security`.
"""

from getpass import getpass

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.user import User, UserRole
from app.schemas.user import UserCreate


def create_admin() -> None:
    """Solicita datos por consola, valida con Pydantic y crea un administrador.

    Ejecuta la inserción dentro de `SessionLocal.begin()`, que gestiona
    automáticamente el commit si el bloque finaliza sin errores o el rollback
    en caso de excepción.
    """

    print("=== Create Administrator ===")

    name = input("Name: ")
    email = input("Email: ")
    password = getpass("Password: ")
    confirmation = getpass("Confirm password: ")

    if password != confirmation:
        print("Passwords do not match.")
        return

    try:
        data = UserCreate(
            name=name,
            email=email,
            password=password,
            role=UserRole.ADMIN
        )

    except ValidationError as error:
        for detail in error.errors():
            field = detail["loc"][0]
            print(f"{field}: {detail['msg']}")

        return

    try:
        with SessionLocal.begin() as db:

            statement = select(User).where(
                User.email == data.email
            )

            existing_user = db.scalar(statement)

            if existing_user is not None:
                print("A user with this email already exists.")
                return

            admin = User(
                name=data.name,
                email=data.email,
                password_hash=hash_password(data.password),
                role=UserRole.ADMIN,
                is_active=True
            )

            db.add(admin)

    except IntegrityError:
        print("Could not create the administrator: integrity error.")
        return

    print("Administrator created successfully.")


if __name__ == "__main__":
    create_admin()