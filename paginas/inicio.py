import streamlit as st

from ventolera import auth, ui
from ventolera.permisos import MATRIZ, ROLES, puede

usuario = auth.usuario_actual()
rol = usuario["rol"]

ui.cabecera(
    f"Hola, {ui.escapar_md(usuario['nombre'])}",
    "Ventolera Studio reúne la generación de imágenes con Stability AI y la edición "
    "de textos con Claude, sobre Amazon Bedrock, para preparar, comentar y aprobar "
    "piezas sin cadenas de correos.",
)

accesos = []
if puede(rol, "generar_imagen"):
    accesos.append(("paginas/generar.py", ":material/auto_awesome:", "Generar imagen",
                    "Describe la pieza, elige modelo, estilo y formato."))
if puede(rol, "ver_galeria"):
    accesos.append(("paginas/galeria.py", ":material/photo_library:", "Galería",
                    "Todas las imágenes del equipo, con filtros y descarga."))

columnas = st.columns(3)
for columna, (pagina, icono, titulo, texto) in zip(columnas, accesos):
    with columna, st.container(border=True, height="stretch"):
        st.markdown(f"#### {icono} {titulo}")
        st.caption(texto)
        st.page_link(pagina, label="Abrir", icon=":material/arrow_forward:")

st.space("small")
st.markdown("#### Permisos de tu rol")
nombres = {
    "generar_imagen": "Generar imágenes",
    "ver_galeria": "Ver la galería",
    "descargar": "Descargar imágenes",
    "editar_texto": "Editar textos con Claude",
    "comentar": "Comentar piezas",
    "enviar_a_revision": "Enviar piezas a revisión",
    "aprobar": "Aprobar o rechazar piezas",
    "ver_costes": "Ver el panel de costes",
    "gestionar_usuarios": "Gestionar usuarios",
}
disponibles = {"generar_imagen", "ver_galeria", "descargar"}
lineas = []
for accion, roles in MATRIZ.items():
    if rol in roles:
        extra = "" if accion in disponibles else " · *próximamente*"
        lineas.append(f":material/check: {nombres[accion]}{extra}")
st.markdown("  \n".join(lineas))

st.caption(f"Has entrado como {ROLES[rol]}. Las imágenes y textos se generan con IA "
           "y necesitan revisión humana antes de publicarse.")
