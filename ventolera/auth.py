"""Inicio de sesión con usuario y contraseña (R8).

Las contraseñas se guardan con bcrypt, que añade una sal aleatoria y es lento
a propósito, así que una filtración de la tabla no revela las contraseñas.
No hay registro abierto: los usuarios los da de alta el administrador. En
producción usaría Amazon Cognito con MFA (ver DECISIONES.md).
"""

import bcrypt
import streamlit as st

from ventolera import datos
from ventolera.permisos import ROLES
from ventolera.ui import escapar_md

# Hash de una contraseña cualquiera. Si el usuario no existe comparo contra él
# igualmente, para que la respuesta tarde lo mismo y no delate qué usuarios
# existen.
_HASH_FICTICIO = bcrypt.hashpw(b"no-existe", bcrypt.gensalt())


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


def autenticar(usuario, contrasena):
    """Devuelve los datos públicos del usuario si la contraseña es correcta."""
    registro = datos.obtener_usuario(usuario)
    if registro is None or not registro.get("activo", True):
        comprobar_contrasena(contrasena, _HASH_FICTICIO.decode("utf-8"))
        return None
    if not comprobar_contrasena(contrasena, registro["hash"]):
        return None
    return {"usuario": registro["usuario"], "nombre": registro["nombre"], "rol": registro["rol"]}


def usuario_actual():
    return st.session_state.get("usuario")


def pantalla_login():
    """Formulario de acceso. Solo consulta DynamoDB al pulsar Entrar."""
    st.title("Ventolera Studio")
    st.caption("Generación de imágenes y edición de contenido de Ventolera Creativa "
               "(agencia ficticia). Prototipo del caso práctico 3.")
    with st.form("login"):
        usuario = st.text_input("Usuario")
        contrasena = st.text_input("Contraseña", type="password")
        enviado = st.form_submit_button("Entrar", type="primary")

    if enviado:
        usuario = usuario.strip().lower()
        sesion = autenticar(usuario, contrasena) if usuario and contrasena else None
        if sesion:
            st.session_state["usuario"] = sesion
            datos.registrar_evento(usuario, "login_ok")
            st.rerun()
        else:
            if usuario:
                datos.registrar_evento(usuario[:40], "login_fallido")
            st.error("Usuario o contraseña incorrectos.")


def barra_lateral():
    """Muestra quién ha entrado y el botón de salir."""
    sesion = usuario_actual()
    with st.sidebar:
        st.write(f"**{escapar_md(sesion['nombre'])}**")
        st.caption(f"Rol: {ROLES[sesion['rol']]}")
        if st.button("Cerrar sesión"):
            datos.registrar_evento(sesion["usuario"], "logout")
            st.session_state.clear()
            st.rerun()
