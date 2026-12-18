"""Pequeñas utilidades de interfaz."""

import re

_ESPECIALES = re.compile(r"([\\`*_{}\[\]()#+\-.!<>|~$:])")


def escapar_md(texto):
    """Escapa el Markdown de un texto escrito por un usuario.

    Streamlit interpreta Markdown en st.write o st.caption. Si un usuario
    escribe [enlace](http://...) o ![imagen](...) en su descripción, no quiero
    que se convierta en un enlace o en una imagen externa en la galería.
    """
    return _ESPECIALES.sub(r"\\\1", texto or "")
