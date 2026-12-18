"""Ventolera Studio: punto de entrada de la aplicación.

    streamlit run app.py

Sin sesión iniciada solo se ve el formulario de acceso. Con sesión, el menú
muestra las páginas que permite el rol del usuario, y cada página vuelve a
comprobar el permiso por si alguien entra por la URL.
"""

import streamlit as st

from ventolera import auth, config
from ventolera.permisos import puede

st.set_page_config(page_title="Ventolera Studio", layout="wide")

if auth.usuario_actual() is None:
    auth.pantalla_login()
    st.stop()

rol = auth.usuario_actual()["rol"]
paginas = [st.Page("paginas/inicio.py", title="Inicio", default=True)]
if puede(rol, "generar_imagen"):
    paginas.append(st.Page("paginas/generar.py", title="Generar imagen", url_path="generar"))
if puede(rol, "ver_galeria"):
    paginas.append(st.Page("paginas/galeria.py", title="Galería", url_path="galeria"))

navegacion = st.navigation(paginas)
auth.barra_lateral()
if config.SIMULAR_BEDROCK:
    st.sidebar.warning("Modo simulado: las imágenes no se generan con Bedrock.")
navegacion.run()
