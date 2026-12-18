"""Ventolera Studio: punto de entrada de la aplicación.

    streamlit run app.py

Sin sesión iniciada solo se ve el formulario de acceso. Con sesión, el menú
muestra las páginas que permite el rol del usuario, y cada página vuelve a
comprobar el permiso por si alguien entra por la URL.
"""

import streamlit as st

from ventolera import auth, config, ui
from ventolera.permisos import puede

st.set_page_config(page_title="Ventolera Studio", page_icon=ui.ICONO, layout="wide")
ui.aplicar_estilos()

if auth.usuario_actual() is None:
    auth.pantalla_login()
    st.stop()

st.logo(ui.LOGO_CLARO, icon_image=ui.ICONO, size="large")

rol = auth.usuario_actual()["rol"]
paginas = [st.Page("paginas/inicio.py", title="Inicio", icon=":material/home:", default=True)]
if puede(rol, "generar_imagen"):
    paginas.append(st.Page("paginas/generar.py", title="Generar imagen",
                           icon=":material/auto_awesome:", url_path="generar"))
if puede(rol, "ver_textos"):
    paginas.append(st.Page("paginas/textos.py", title="Textos",
                           icon=":material/edit_note:", url_path="textos"))
if puede(rol, "ver_galeria"):
    paginas.append(st.Page("paginas/galeria.py", title="Galería",
                           icon=":material/photo_library:", url_path="galeria"))

navegacion = st.navigation(paginas)
auth.barra_lateral()
if config.SIMULAR_BEDROCK:
    st.sidebar.caption(":material/science: Modo simulado: sin llamadas a Bedrock")
ui.aviso_pendiente()
navegacion.run()
