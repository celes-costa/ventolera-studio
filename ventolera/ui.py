"""Piezas de interfaz comunes: cabeceras, etiquetas de estado y textos seguros.

El aspecto general (colores, tipografía, esquinas) está en el tema de
.streamlit/config.toml. Aquí solo hay componentes que se repiten.
"""

import re

import streamlit as st

LOGO = "static/logo.svg"
ICONO = "static/icono.svg"

ESTADOS = {
    "borrador": ("Borrador", "gray"),
    "en_revision": ("En revisión", "orange"),
    "aprobado": ("Aprobado", "green"),
    "rechazado": ("Rechazado", "red"),
}

_ESPECIALES = re.compile(r"([\\`*_{}\[\]()#+\-.!<>|~$:])")


def escapar_md(texto):
    """Escapa el Markdown de un texto escrito por un usuario.

    Streamlit interpreta Markdown en st.write o st.caption. Si un usuario
    escribe [enlace](http://...) o ![imagen](...) en su descripción, no quiero
    que se convierta en un enlace o en una imagen externa en la galería.
    """
    return _ESPECIALES.sub(r"\\\1", texto or "")


def cabecera(titulo, subtitulo=None):
    """Título de página con una línea de explicación debajo."""
    st.markdown(f"## {titulo}")
    if subtitulo:
        st.caption(subtitulo)


def etiqueta_estado(estado):
    nombre, color = ESTADOS[estado]
    st.badge(nombre, color=color)
