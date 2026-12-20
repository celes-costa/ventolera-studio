"""Piezas de interfaz comunes: estilos, cabeceras, etiquetas y textos seguros.

El aspecto general (colores, tipografía, esquinas) está en el tema de
.streamlit/config.toml. Aquí hay una capa pequeña de CSS para lo que el tema
no cubre y los componentes que se repiten.
"""

import re
from datetime import datetime

import streamlit as st

from ventolera import config, datos

LOGO = "static/logo.svg"
LOGO_CLARO = "static/logo_claro.svg"   # para fondos oscuros
ICONO = "static/icono.svg"

ESTADOS = {
    "borrador": ("Borrador", "gray"),
    "en_revision": ("En revisión", "orange"),
    "aprobado": ("Aprobado", "green"),
    "rechazado": ("Cambios pedidos", "red"),   # el estado "rechazado" del plan
}
# Cada estado lleva siempre el mismo color y el mismo icono, en listas, tarjetas y
# cabeceras, para reconocerlo de un vistazo aunque haya muchas piezas (I30).
ICONOS_ESTADO = {
    "borrador": ":material/edit:",
    "en_revision": ":material/hourglass_top:",
    "aprobado": ":material/check_circle:",
    "rechazado": ":material/undo:",
}


def badge_estado(estado):
    """Etiqueta de estado en Markdown, con su color y su icono."""
    nombre, color = ESTADOS[estado]
    return f":{color}-badge[{ICONOS_ESTADO[estado]} {nombre}]"

_ESPECIALES = re.compile(r"([\\`*_{}\[\]()#+\-.!<>|~$:])")


def escapar_md(texto):
    """Escapa el Markdown de un texto escrito por un usuario.

    Streamlit interpreta Markdown en st.write o st.caption. Si un usuario
    escribe [enlace](http://...) o ![imagen](...) en su descripción, no quiero
    que se convierta en un enlace o en una imagen externa en la galería.
    """
    return _ESPECIALES.sub(r"\\\1", texto or "")


# CSS mínimo. Solo toca contenedores con clave propia (clase st-key-...) y
# unos pocos selectores data-testid de Streamlit. Si una versión nueva de
# Streamlit los cambia, la app sigue funcionando con el aspecto del tema.
_CSS = """
<style>
[data-testid="stMainBlockContainer"] { padding: 2.25rem 2.5rem 4rem; max-width: 1320px; }
@media (max-width: 640px) { [data-testid="stMainBlockContainer"] { padding: 4rem 1rem 3rem; } .st-key-hero { padding: 1.5rem 1.25rem !important; } }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stMainBlockContainer"] h1 { padding-top: .1rem; }
/* Píldoras marcadas: relleno azul noche para que se vea bien la elección */
[data-testid="stMainBlockContainer"] button[data-variant][aria-checked="true"] {
  background: #0A2540; border-color: #0A2540;
}
[data-testid="stMainBlockContainer"] button[data-variant][aria-checked="true"] * { color: #FFFFFF; }

/* Tarjetas blancas con sombra suave sobre el fondo gris */
[class*="st-key-tarjeta"], [data-testid="stMetric"] {
  background: #FFFFFF;
  box-shadow: 0 1px 2px rgba(15, 23, 42, .04), 0 4px 16px rgba(15, 23, 42, .05);
}
[class*="st-key-tarjeta"] { border: 1px solid #E2E6EC; border-radius: .875rem; padding: 1.1rem; }
[class*="st-key-tarjeta"] img, [class*="st-key-lienzo"] img { border-radius: .6rem; }
[data-testid="stMetric"] { border-radius: .875rem; }

/* Galería: la imagen manda; título en una sola línea */
[class*="st-key-tarjeta_img"] { padding: .6rem .6rem .8rem; }
[class*="st-key-tarjeta_img"] [data-testid="stImage"] img { aspect-ratio: 1 / 1; object-fit: cover; background: #EEF1F5; }
.vs-titulo { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin: 0; }
.vs-sin-cliente { color: #B45309; }
.vs-desc { color: #475569; font-size: .875rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin: 0; }

/* Filas de las listas: franja de color con el estado (I30) */
[class*="st-key-fila_"] { border-left: 3px solid #CBD5E1; padding: .15rem 0 .15rem .85rem; border-radius: 2px; }
[class*="st-key-fila_"][class*="_en_revision_"] { border-left-color: #F59E0B; }
[class*="st-key-fila_"][class*="_rechazado_"] { border-left-color: #EF4444; }
[class*="st-key-fila_"][class*="_aprobado_"] { border-left-color: #22A06B; }

/* Miniatura de la galería con el estado encima (I30) */
.vs-miniatura { position: relative; }
.vs-miniatura img { width: 100%; aspect-ratio: 1 / 1; object-fit: cover; border-radius: .6rem; display: block; background: #EEF1F5; }
.vs-chip-estado { position: absolute; top: .5rem; left: .5rem; font-size: .75rem; font-weight: 600;
  padding: .15rem .55rem; border-radius: 999px; box-shadow: 0 1px 3px rgba(10,37,64,.25); }
.vs-chip-borrador { background: #F1F5F9; color: #334155; }
.vs-chip-en_revision { background: #FEF3C7; color: #92400E; }
.vs-chip-aprobado { background: #DCFCE7; color: #166534; }
.vs-chip-rechazado { background: #FEE2E2; color: #991B1B; }

/* Barra "Cómo va el trabajo" del inicio (I30) */
.vs-barra { display: flex; gap: 3px; height: 12px; border-radius: 999px; overflow: hidden; margin: .35rem 0 .7rem; background: #EEF1F5; }
.vs-seg { display: block; height: 100%; }
.vs-seg-borrador { background: #94A3B8; } .vs-seg-rechazado { background: #EF4444; }
.vs-seg-en_revision { background: #F59E0B; } .vs-seg-aprobado { background: #22A06B; }
.vs-leyenda { display: flex; flex-wrap: wrap; gap: .4rem 1.3rem; font-size: .875rem; color: #475569; }
.vs-ley b { color: #0A2540; margin-left: .2rem; }
.vs-punto { display: inline-block; width: .6rem; height: .6rem; border-radius: 50%; margin-right: .4rem; }

/* Tablero por estados (I30) */
[class*="st-key-columna_tablero"] { background: #EEF2F6; border-radius: .9rem; padding: .75rem .6rem; min-height: 60vh; }
.vs-col-titulo { font-weight: 600; color: #0A2540; margin: 0 0 .25rem; display: flex; align-items: center; }
.vs-col-titulo span { margin-left: auto; background: #FFFFFF; border-radius: 999px; padding: 0 .55rem; font-size: .8rem; color: #475569; }
[class*="st-key-mini_"] { background: #FFFFFF; border: 1px solid #E2E6EC; border-radius: .7rem; padding: .6rem .7rem; gap: .1rem; }
[class*="st-key-mini_"]:hover { border-color: #A9BCD0; box-shadow: 0 2px 8px rgba(10,37,64,.08); }
[class*="st-key-mini_rechazado"] { border-left: 3px solid #EF4444; }
[class*="st-key-mini_en_revision"] { border-left: 3px solid #F59E0B; }
[class*="st-key-mini_aprobado"] { border-left: 3px solid #22A06B; }
.vs-mini-img { width: 100%; height: 110px; object-fit: cover; border-radius: .5rem; display: block; margin-bottom: .35rem; }

/* Zona de edición de Textos (I31) */
.st-key-barra_claude { background: #F3F8FD; border: 1px solid #D6E6F5; border-radius: .7rem; padding: .35rem .5rem; }
.st-key-barra_claude button { min-height: 2.1rem; padding: .2rem .7rem; }
.st-key-tarjeta_editor textarea { font-size: 1rem; line-height: 1.6; }
.st-key-tarjeta_propuesta { border: 1.5px solid #8FC3EE !important; background: #FBFDFF; }
.st-key-tarjeta_propuesta .vs-diff { font-size: 1rem; background: #FFFFFF; border: 1px solid #E2E6EC; border-radius: .6rem; padding: .75rem .9rem; }

/* Lienzo de la página Generar */
[class*="st-key-lienzo"] {
  background: #FFFFFF; border: 1px dashed #C9D2DD; border-radius: 1rem; padding: 1.25rem;
}

/* Panel de marca del login */
/* Fondo: mosaico de imágenes generadas con la propia app (I30), oscurecido abajo
   para que el texto se lea bien. */
.st-key-panel_marca {
  background:
    linear-gradient(180deg, rgba(7, 26, 46, .55) 0%, rgba(7, 26, 46, .35) 30%,
                    rgba(7, 26, 46, .88) 62%, #071A2E 100%),
    url("app/static/login/collage.jpg") center / cover no-repeat, #0A2540;
  border-radius: 1.25rem; padding: 2.75rem 2.5rem; min-height: 82vh; color: #DCE6F0;
  justify-content: space-between;
}
.st-key-panel_marca .vs-etiqueta-ia { display: inline-block; font-size: .75rem; color: #DCE6F0;
  background: rgba(7, 26, 46, .7); border: 1px solid rgba(255,255,255,.18);
  border-radius: 999px; padding: .2rem .65rem; margin: 0; }
.st-key-panel_marca h1 { color: #FFFFFF; font-size: 2.4rem; line-height: 1.15; }
.st-key-panel_marca p, .st-key-panel_marca li { color: #B8C7D9; }
.st-key-panel_marca [data-testid="stCaptionContainer"] { color: #7F93AB; }

/* Textos pequeños de la barra lateral oscura con más contraste */
[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p { color: #C9D6E4; opacity: 1; }

/* Bloque principal del inicio */
.st-key-hero {
  background:
    radial-gradient(70% 120% at 100% 0%, rgba(143, 211, 255, .20) 0%, rgba(143, 211, 255, 0) 60%),
    linear-gradient(135deg, #0A2540 0%, #0F3256 55%, #154873 100%);
  border-radius: 1.25rem; padding: 2rem 2.25rem;
}
.st-key-hero h1 { color: #FFFFFF; }
.st-key-hero p { color: #B8C7D9; }
.st-key-hero button { background: #FFFFFF; border-color: #FFFFFF; }
.st-key-hero button * { color: #0A2540; }
.st-key-hero button:hover { background: #DCEFFF; border-color: #DCEFFF; }

/* Lista de textos: título en una línea y la opción elegida resaltada */
.st-key-tarjeta_lista [data-testid="stRadio"], .st-key-tarjeta_lista [role="radiogroup"] { width: 100%; min-width: 0; }
.st-key-tarjeta_lista [role="radiogroup"] { gap: .15rem; }
.st-key-tarjeta_lista [role="radiogroup"] > div {
  padding: .45rem .5rem; border-radius: .6rem; width: 100%; min-width: 0; overflow: hidden; box-sizing: border-box; }
.st-key-tarjeta_lista [role="radiogroup"] > div[data-selected="true"] { background: #EEF3F8; }
.st-key-tarjeta_lista [data-testid="stRadioOption"],
.st-key-tarjeta_lista [data-testid="stRadioOption"] > div { min-width: 0; max-width: 100%; }
.st-key-tarjeta_lista [data-testid="stRadioOption"] [data-testid="stMarkdownContainer"] { min-width: 0; overflow: hidden; }
.st-key-tarjeta_lista [data-testid="stRadioOption"] [data-testid="stMarkdownContainer"] p {
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-weight: 500; }

/* Avisos breves abajo a la derecha, para que no tapen la columna de revisión */
[data-testid="stToastContainer"] { top: auto !important; bottom: 1.25rem; }

/* Degradados sutiles con los azules de la marca, solo en tres sitios: barra
   lateral, bloque de bienvenida del inicio y botón principal de Generar. */
[data-testid="stSidebar"] { background: linear-gradient(180deg, #0D2C4C 0%, #0A2540 45%, #071A2E 100%); }
[data-testid="stSidebarContent"] { background: transparent; }
.st-key-tarjeta_formulario [data-testid="stBaseButton-primaryFormSubmit"]:not(:disabled) {
  background: linear-gradient(135deg, #0A2540 0%, #174B7A 100%); border-color: transparent;
}
.st-key-tarjeta_formulario [data-testid="stBaseButton-primaryFormSubmit"]:not(:disabled):hover {
  background: linear-gradient(135deg, #0F3256 0%, #1F5E96 100%);
}

/* Etiqueta de sección pequeña en mayúsculas */
.vs-seccion { font-size: .75rem; letter-spacing: .08em; text-transform: uppercase;
  color: #64748B; font-weight: 600; margin: 0 0 -1.25rem; }
/* Cabecera de la pieza (Textos y ficha de Galería): cliente, pasos y turno */
/* Dentro de la ventana de la Galería Streamlit encoge los títulos: mismo tamaño que en Textos */
[class*="st-key-tarjeta_cabecera"] h3 { font-size: 1.125rem !important; }
.vs-meta { font-size: .875rem; color: #475569; margin: 0 0 .5rem; }
.vs-meta b { color: #0F172A; font-weight: 600; }
.vs-meta .falta { color: #C2570C; font-weight: 600; }
.vs-pasos { display: flex; align-items: center; gap: .5rem; flex-wrap: wrap; font-size: .8125rem; }
.vs-paso { display: inline-flex; align-items: center; gap: .375rem; color: #94A3B8;
  font-weight: 500; white-space: nowrap; }
.vs-paso i { width: 1.25rem; height: 1.25rem; border-radius: 50%; border: 2px solid #CBD5E1;
  display: inline-grid; place-items: center; font-style: normal; font-size: .6875rem; box-sizing: border-box; }
.vs-paso.hecho { color: #1F7A45; }
.vs-paso.hecho i { background: #1F7A45; border-color: #1F7A45; color: #FFFFFF; }
.vs-paso.ahora { color: #C2570C; font-weight: 650; }
.vs-paso.ahora i { border-color: #C2570C; background: #FFF1E3; }
.vs-paso.pedido { color: #B42318; font-weight: 650; }
.vs-paso.pedido i { border-color: #B42318; background: #FDECEC; }
.vs-linea { width: 2rem; height: 2px; background: #CBD5E1; }
.vs-linea.ok { background: #1F7A45; }
.vs-turno { font-size: .8125rem; font-weight: 600; color: #475569; margin: 0; text-align: right; }
.vs-turno.toca { color: #C2570C; }
[class*="st-key-franja_briefing"] { background: #F3F8FD; border: 1px solid #D6E6F5;
  border-radius: .625rem; padding: .6rem .9rem; }
/* Campos editables: fondo blanco y borde visible para que no parezcan desactivados (I25).
   El fondo gris del tema queda para lo que solo se lee. */
.stTextArea div:has(> textarea), .stTextInput div:has(> input),
.stNumberInput div:has(> input) {
  background: #FFFFFF; border-color: #B8C3D1;
}
.stTextArea div:has(> textarea):focus-within, .stTextInput div:has(> input):focus-within {
  border-color: #0B6BCB; box-shadow: 0 0 0 3px rgba(11, 107, 203, .15);
}
/* Pestañas algo más marcadas: son la forma de llegar al historial */
[data-testid="stTabs"] button[role="tab"] p { font-size: .95rem; font-weight: 600; }
/* Lista de Textos: filas más juntas */
[class*="st-key-tarjeta_bandeja"] hr { margin: .25rem 0; }
</style>
"""


def aplicar_estilos():
    """Inyecta la capa de CSS. Se llama una vez por ejecución desde app.py."""
    st.html(_CSS)


def cabecera(titulo, subtitulo=None, seccion=None):
    """Título de página con una línea de explicación debajo."""
    if seccion:
        st.html(f'<p class="vs-seccion">{seccion}</p>')
    st.markdown(f"# {titulo}")
    if subtitulo:
        st.caption(subtitulo)


def aviso_pendiente():
    """Muestra el aviso que dejó la ejecución anterior (antes de un st.rerun)."""
    texto = st.session_state.pop("aviso", None)
    if texto:
        st.toast(texto, icon=":material/check_circle:")


@st.cache_data(ttl=600, show_spinner=False)
def url_imagen(s3_key):
    """URL prefirmada para mostrar una imagen privada de S3.

    Firmar no llama a AWS, pero si la URL cambia en cada clic el navegador
    vuelve a descargar la imagen. La guardo 10 minutos; caduca a los 15.
    """
    return datos.url_firmada(s3_key)


def fecha_local(iso):
    """Fecha ISO en UTC -> "19/12/2026 00:14" en hora de Madrid."""
    return datetime.fromisoformat(iso).astimezone(config.ZONA_HORARIA).strftime("%d/%m/%Y %H:%M")


def iniciales(nombre):
    partes = [p for p in nombre.replace("(", " ").split() if p[:1].isalpha()]
    return "".join(p[0] for p in partes[:2]).upper() or "?"


def etiqueta_estado(estado):
    nombre, color = ESTADOS[estado]
    st.badge(nombre, color=color, icon=ICONOS_ESTADO[estado])
