"""Tokens firmados de la API (JWT con HS256).

Hay dos tipos y cada uno lleva su "audiencia" para que no se puedan cambiar
uno por otro:

- sesion: sustituye a la sesión de Streamlit. Tras el login, el navegador lo
  guarda y lo manda en cada petición. Caduca en 8 horas.
- propuesta: envuelve una propuesta de Claude ya calculada (texto, modelo,
  tokens y coste). Al aceptarla, el navegador devuelve el token y la API
  guarda la versión con esos datos sin poder ser manipulados. Así la API no
  necesita guardar nada entre una petición y la siguiente. Caduca en 1 hora.

La clave que firma está en la variable de entorno VENTOLERA_JWT_SECRETO (en
Lambda la pone el despliegue y AWS la cifra en reposo). Nunca está en el
código ni en GitHub.
"""

import os
from datetime import datetime, timedelta, timezone

import jwt

ALGORITMO = "HS256"
DURACION = timedelta(hours=8)  # una jornada de trabajo
DURACION_PROPUESTA = timedelta(hours=1)


class TokenInvalido(Exception):
    """El token falta, está mal firmado, es de otro tipo o ha caducado."""


def _secreto():
    secreto = os.getenv("VENTOLERA_JWT_SECRETO", "")
    if len(secreto) < 32:
        # Mejor fallar que firmar con una clave débil o vacía.
        raise RuntimeError("Falta VENTOLERA_JWT_SECRETO (mínimo 32 caracteres).")
    return secreto


def _firmar(datos, audiencia, duracion):
    ahora = datetime.now(timezone.utc)
    return jwt.encode({**datos, "aud": audiencia, "iat": ahora, "exp": ahora + duracion},
                      _secreto(), algorithm=ALGORITMO)


def _leer(token, audiencia):
    try:
        return jwt.decode(token, _secreto(), algorithms=[ALGORITMO], audience=audiencia,
                          options={"require": ["exp", "aud"]})
    except jwt.PyJWTError as error:
        raise TokenInvalido(str(error)) from error


def crear(usuario):
    """Token de sesión con el usuario, su nombre y su rol."""
    return _firmar({"sub": usuario["usuario"], "nombre": usuario["nombre"],
                    "rol": usuario["rol"]}, "sesion", DURACION)


def leer(token):
    """Devuelve el usuario del token de sesión o lanza TokenInvalido."""
    datos = _leer(token, "sesion")
    if "sub" not in datos:
        raise TokenInvalido("Token sin usuario")
    return {"usuario": datos["sub"], "nombre": datos["nombre"], "rol": datos["rol"]}


def firmar_propuesta(datos):
    return _firmar({"datos": datos}, "propuesta", DURACION_PROPUESTA)


def leer_propuesta(token):
    return _leer(token, "propuesta")["datos"]
