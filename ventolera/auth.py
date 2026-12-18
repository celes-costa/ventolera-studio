"""Inicio de sesión con usuario y contraseña (R8).

Las contraseñas se guardan con bcrypt, que añade una sal aleatoria y es lento
a propósito, así que una filtración de la tabla no revela las contraseñas.
No hay registro abierto: los usuarios los da de alta el administrador. En
producción usaría Amazon Cognito con MFA (ver DECISIONES.md).
"""

import bcrypt
import streamlit as st

from ventolera import datos
from ventolera.contrasenas import comprobar_contrasena
from ventolera.permisos import ROLES
from ventolera.ui import LOGO, escapar_md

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


def usuario_actual():
    return st.session_state.get("usuario")


def pantalla_login():
    """Formulario de acceso. Solo consulta DynamoDB al pulsar Entrar."""
    _, centro, _ = st.columns([1, 1.1, 1])
    with centro:
        st.space("large")
        st.image(LOGO, width=220)
        st.caption("Imágenes y textos con IA generativa para el equipo de Ventolera "
                   "Creativa, agencia ficticia del caso práctico 3.")
        with st.form("login", border=True):
            usuario = st.text_input("Usuario", placeholder="tu usuario")
            contrasena = st.text_input("Contraseña", type="password")
            enviado = st.form_submit_button("Entrar", type="primary", width="stretch")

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
                st.error("Usuario o contraseña incorrectos.", icon=":material/lock:")
        st.caption("Acceso solo con usuario dado de alta por la agencia. "
                   "Al recargar la página hay que volver a entrar.")


def barra_lateral():
    """Tarjeta con quién ha entrado y el botón de salir."""
    sesion = usuario_actual()
    with st.sidebar, st.container(border=True):
        st.markdown(f"**{escapar_md(sesion['nombre'])}**")
        st.badge(ROLES[sesion["rol"]], color="primary", icon=":material/badge:")
        if st.button("Cerrar sesión", icon=":material/logout:", type="tertiary"):
            datos.registrar_evento(sesion["usuario"], "logout")
            st.session_state.clear()
            st.rerun()
