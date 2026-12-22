"""Comprobación de usuario y contraseña, sin Streamlit (R8).

La usan la pantalla de login de Streamlit (auth.py) y la API (api/main.py),
así que las dos versiones de la app validan igual.
"""

import bcrypt

from ventolera import datos
from ventolera.contrasenas import comprobar_contrasena

# Hash de una contraseña cualquiera. Si el usuario no existe comparo contra él
# igualmente, para que la respuesta tarde lo mismo y no delate qué usuarios
# existen.
_HASH_FICTICIO = bcrypt.hashpw(b"no-existe", bcrypt.gensalt())


def autenticar(usuario, contrasena):
    """Devuelve los datos públicos del usuario si la contraseña es correcta."""
    registro = datos.obtener_usuario(usuario)
    if registro is None or not registro.get("activo", True):
        comprobar_contrasena(contrasena, _HASH_FICTICIO.decode("utf-8"))
        return None
    if not comprobar_contrasena(contrasena, registro["hash"]):
        return None
    return {"usuario": registro["usuario"], "nombre": registro["nombre"], "rol": registro["rol"]}
