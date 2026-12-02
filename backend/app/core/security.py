"""
Provee primitivas criptográficas para contraseñas y tokens de sesión.

Separa el hashing lento y resistente a fuerza bruta para contraseñas (Argon2
vía `pwdlib`) del hashing rápido SHA-256 utilizado para almacenar tokens de
sesión aleatorios de alta entropía en PostgreSQL.
"""

import hashlib
import secrets

from pwdlib import PasswordHash


# PasswordHash.recommended() configura Argon2id con parámetros seguros por defecto.
password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Genera un hash Argon2id seguro para almacenar la contraseña.

    Args:
        password: Contraseña en texto plano proporcionada por el usuario.

    Returns:
        str: Hash Argon2id codificado con su salt y parámetros.
    """
    return password_hasher.hash(password)


def verify_password(
    password: str,
    password_hash: str
) -> bool:
    """Comprueba una contraseña en texto plano contra su hash Argon2 almacenado.

    Args:
        password: Contraseña ingresada durante el inicio de sesión.
        password_hash: Hash almacenado en la tabla `users`.

    Returns:
        bool: True si la contraseña coincide; False en caso contrario.
    """
    return password_hasher.verify(password, password_hash)


def generate_session_token() -> str:
    """Genera un token opaco aleatorio con 256 bits de entropía criptográfica.

    Returns:
        str: Token URL-safe listo para enviarse en una cookie HttpOnly.
    """
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    """Calcula el hash SHA-256 de un token de sesión para persistirlo en BD.

    Se usa SHA-256 en lugar de Argon2 porque el token ya posee 256 bits de
    entropía aleatoria (impracticable de adivinar por fuerza bruta) y se valida
    en cada petición autenticada, donde Argon2 añadiría latencia innecesaria.

    Args:
        token: Token de sesión en claro recibido desde la cookie.

    Returns:
        str: Representación hexadecimal de 64 caracteres del digest SHA-256.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()