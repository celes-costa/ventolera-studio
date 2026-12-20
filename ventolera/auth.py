"""Inicio de sesión con usuario y contraseña (R8).

Las contraseñas se guardan con bcrypt, que añade una sal aleatoria y es lento
a propósito, así que una filtración de la tabla no revela las contraseñas.
No hay registro abierto: los usuarios los da de alta el administrador. En
producción usaría Amazon Cognito con MFA (ver DECISIONES.md).
"""

import html

import bcrypt
import streamlit as st

from ventolera import datos
from ventolera.contrasenas import comprobar_contrasena
from ventolera.permisos import ROLES
from ventolera.ui import LOGO_CLARO, escapar_md, iniciales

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
    """Pantalla de acceso en dos mitades: la marca a la izquierda y el formulario
    a la derecha. Solo consulta DynamoDB al pulsar Entrar."""
    marca, formulario = st.columns([1.15, 1], gap="large")
    with marca, st.container(key="panel_marca"):
        with st.container(horizontal=True, vertical_alignment="center"):
            st.image(LOGO_CLARO, width=210)
            st.space("stretch")
            # El fondo son imágenes hechas con la propia app: se dice, como en todo
            # lo que genera la IA (R11).
            st.html('<p class="vs-etiqueta-ia">Fondo generado con IA en esta app</p>')
        st.space(260)
        st.markdown("# Imágenes y textos de campaña, en un mismo sitio")
        st.markdown(
            ":material/auto_awesome: Genera imágenes con Stability AI\n\n"
            ":material/edit_note: Corrige y adapta textos con Claude\n\n"
            ":material/task_alt: Comenta, revisa y aprueba sin cadenas de correos"
        )
        st.space("large")
        st.caption("Ventolera Creativa es una agencia ficticia del caso práctico 3. "
                   "Todo lo que genera la IA pasa por revisión humana.")

    with formulario:
        st.space(140)
        _, centro, _ = st.columns([0.12, 1, 0.12])
        with centro:
            st.markdown("## Inicia sesión")
            st.caption("Usa el usuario que te ha dado la agencia.")
            with st.form("login", border=False):
                usuario = st.text_input("Usuario", placeholder="p. ej. disenador")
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
            st.caption(":material/info: Al recargar la página hay que volver a entrar.")


def barra_lateral():
    """Quién ha entrado y el botón de salir, al pie del menú."""
    sesion = usuario_actual()
    with st.sidebar:
        foto, texto = st.columns([0.22, 0.78], vertical_alignment="center")
        foto.html(f'<div style="width:36px;height:36px;border-radius:50%;background:#8FD3FF;'
                  f'color:#0A2540;display:flex;align-items:center;justify-content:center;'
                  f'font-weight:700;font-size:.85rem">{html.escape(iniciales(sesion["nombre"]))}</div>')
        texto.markdown(f"**{escapar_md(sesion['nombre'])}**  \n"
                       f"{ROLES[sesion['rol']]}")
        if st.button("Cerrar sesión", icon=":material/logout:", type="tertiary"):
            datos.registrar_evento(sesion["usuario"], "logout")
            st.session_state.clear()
            st.rerun()
