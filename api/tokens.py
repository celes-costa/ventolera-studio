"""Tokens de sesión de la API (JWT firmado con HS256).

Sustituyen a la sesión de Streamlit: tras el login, el navegador guarda el
token y lo manda en cada petición. La clave que firma está en la variable de
entorno VENTOLERA_JWT_SECRETO (en Lambda la pone el despliegue y AWS la
cifra en reposo). Nunca está en el código ni en GitHub.
"""

import os
from datetime import datetime, timedelta, timezone

import jwt

ALGORITMO = "HS256"
DURACION = timedelta(hours=8)  # una jornada de trabajo


class TokenInvalido(Exception):
    """El token falta, está mal firmado o ha caducado."""


def _secreto():
    secreto = os.getenv("VENTOLERA_JWT_SECRETO", "")
    if len(secreto) < 32:
        # Mejor fallar que firmar con una clave débil o vacía.
        raise RuntimeError("Falta VENTOLERA_JWT_SECRETO (mínimo 32 caracteres).")
    return secreto


def crear(usuario):
    """Token con el usuario, su nombre y su rol, que caduca en 8 horas."""
    ahora = datetime.now(timezone.utc)
    datos = {
        "sub": usuario["usuario"],
        "nombre": usuario["nombre"],
        "rol": usuario["rol"],
        "iat": ahora,
        "exp": ahora + DURACION,
    }
    return jwt.encode(datos, _secreto(), algorithm=ALGORITMO)


def leer(token):
    """Devuelve el usuario del token o lanza TokenInvalido."""
    try:
        datos = jwt.decode(
            token, _secreto(), algorithms=[ALGORITMO], options={"require": ["exp", "sub"]}
        )
    except jwt.PyJWTError as error:
        raise TokenInvalido(str(error)) from error
    return {"usuario": datos["sub"], "nombre": datos["nombre"], "rol": datos["rol"]}
