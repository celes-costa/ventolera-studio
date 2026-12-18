import streamlit as st

from ventolera import auth
from ventolera.permisos import MATRIZ, ROLES

usuario = auth.usuario_actual()

st.title(f"Hola, {usuario['nombre']}")
st.write(
    "Ventolera Studio reúne en un solo sitio la generación de imágenes con "
    "Stability AI y la edición de textos con Claude, sobre Amazon Bedrock, "
    "para que el equipo de Ventolera Creativa prepare, comente y apruebe sus "
    "piezas sin cadenas de correos."
)

st.subheader("Qué puedes hacer con tu rol")
nombres = {
    "generar_imagen": "Generar imágenes",
    "ver_galeria": "Ver la galería",
    "descargar": "Descargar imágenes",
    "editar_texto": "Editar textos con Claude (próximamente)",
    "comentar": "Comentar piezas (próximamente)",
    "enviar_a_revision": "Enviar piezas a revisión (próximamente)",
    "aprobar": "Aprobar o rechazar piezas (próximamente)",
    "ver_costes": "Ver el panel de costes (próximamente)",
    "gestionar_usuarios": "Gestionar usuarios (próximamente)",
}
for accion, roles in MATRIZ.items():
    if usuario["rol"] in roles:
        st.write(f"- {nombres[accion]}")

st.caption(f"Has entrado como {ROLES[usuario['rol']]}. Todas las imágenes y textos "
           "son generados con IA y requieren revisión humana antes de publicarse.")
