"""Hash y comprobación de contraseñas con bcrypt.

Está aparte de auth.py para que el script de alta de usuarios funcione en
AWS CloudShell sin instalar Streamlit.
"""

import bcrypt


def hash_contrasena(contrasena):
    clave = contrasena.encode("utf-8")
    if len(clave) > 72:  # bcrypt no admite más de 72 bytes
        raise ValueError("La contraseña no puede pasar de 72 bytes.")
    return bcrypt.hashpw(clave, bcrypt.gensalt()).decode("utf-8")


def comprobar_contrasena(contrasena, hash_guardado):
    clave = contrasena.encode("utf-8")
    if len(clave) > 72:
        return False
    return bcrypt.checkpw(clave, hash_guardado.encode("utf-8"))
