"""Página Galería (R3).

Muestra las imágenes de todo el equipo, con filtros y descarga. Las imágenes
están en un bucket privado: el navegador las carga con URL prefirmadas que
caducan a los 15 minutos, así que el enlace no sirve si se comparte fuera.
"""

import html
from datetime import datetime

import streamlit as st

from ventolera import auth, config, costes, datos, estilos, ui
from ventolera.ui import escapar_md
from ventolera.permisos import puede

POR_PAGINA = 16
COLUMNAS = 4

usuario = auth.usuario_actual()
if not puede(usuario["rol"], "ver_galeria"):
    st.error("Tu rol no permite ver la galería.")
    st.stop()


def fecha_local(iso):
    return datetime.fromisoformat(iso).astimezone(config.ZONA_HORARIA).strftime("%d/%m/%Y %H:%M")


@st.dialog("Detalle de la pieza", width="large")
def ver_detalle(imagen):
    """Ventana con la imagen en grande, sus datos y la descarga."""
    grande, datos_pieza = st.columns([1.5, 1], gap="medium")
    grande.image(ui.url_imagen(imagen["s3_key"]))
    with datos_pieza:
        ui.etiqueta_estado(imagen["estado"])
        st.markdown(f"**{escapar_md(imagen['descripcion'])}**")
        st.caption(f"{escapar_md(imagen['autor_nombre'])} · {fecha_local(imagen['fecha'])}")
        st.markdown(
            f"**Modelo:** {escapar_md(imagen['modelo_nombre'])}  \n"
            f"**Estilo:** {estilos.ESTILOS[imagen['estilo']]['nombre']}  \n"
            f"**Formato:** {imagen['aspecto']} · **Semilla:** {imagen['semilla']}  \n"
            f"**Coste:** {costes.formato_usd(imagen['coste_usd'])}"
        )
        if puede(usuario["rol"], "descargar"):
            # La URL de descarga se firma en el momento y caduca a los 15 minutos.
            nombre = f"ventolera_{imagen['activo_id'][:8]}.png"
            st.link_button("Descargar PNG", datos.url_firmada(imagen["s3_key"], nombre),
                           icon=":material/download:", type="primary", width="stretch")
    with st.expander("Prompt enviado al modelo"):
        st.code(imagen["prompt_modelo"], language=None, wrap_lines=True)
        if imagen["negative_prompt"]:
            st.write("**Prompt negativo:**")
            st.code(imagen["negative_prompt"], language=None, wrap_lines=True)


imagenes = datos.listar_imagenes()
ui.cabecera("Galería", f"{len(imagenes)} piezas del equipo, de la más reciente a la más antigua.",
            seccion="Biblioteca")

if not imagenes:
    st.info("Todavía no hay imágenes. Genera la primera desde Generar imagen.",
            icon=":material/photo_library:")
    st.stop()

# Barra de filtros compacta: búsqueda, estado a la vista y el resto en un desplegable.
busqueda, estado, mas = st.columns([2.2, 2.6, 1], vertical_alignment="bottom")
texto = busqueda.text_input("Buscar", placeholder="Buscar en las descripciones",
                            label_visibility="collapsed", icon=":material/search:")
filtro_estado = estado.pills("Estado", list(ui.ESTADOS), selection_mode="multi",
                             format_func=lambda e: ui.ESTADOS[e][0],
                             label_visibility="collapsed")
with mas.popover("Filtros", icon=":material/filter_list:", width="stretch"):
    autores = sorted({i["autor_nombre"] for i in imagenes})
    filtro_autor = st.multiselect("Autor", autores, placeholder="Todos")
    filtro_estilo = st.multiselect("Estilo", list(estilos.ESTILOS),
                                   format_func=lambda e: estilos.ESTILOS[e]["nombre"],
                                   placeholder="Todos")

texto = texto.strip().lower()
filtradas = [
    i for i in imagenes
    if (not texto or texto in i["descripcion"].lower())
    and (not filtro_autor or i["autor_nombre"] in filtro_autor)
    and (not filtro_estilo or i["estilo"] in filtro_estilo)
    and (not filtro_estado or i["estado"] in filtro_estado)
]
if len(filtradas) != len(imagenes):
    st.caption(f"{len(filtradas)} de {len(imagenes)} imágenes")
if not filtradas:
    st.info("Ninguna imagen cumple los filtros.", icon=":material/filter_alt_off:")
    st.stop()

paginas = max((len(filtradas) - 1) // POR_PAGINA + 1, 1)
pagina = st.segmented_control("Página", range(1, paginas + 1), default=1) if paginas > 1 else 1
pagina = pagina or 1
visibles = filtradas[(pagina - 1) * POR_PAGINA: pagina * POR_PAGINA]

columnas = st.columns(COLUMNAS)
for n, imagen in enumerate(visibles):
    with columnas[n % COLUMNAS], st.container(key=f"tarjeta_img_{imagen['activo_id']}"):
        st.image(ui.url_imagen(imagen["s3_key"]))
        # Título en una línea con puntos suspensivos; el texto completo, al pasar el ratón.
        st.html(f'<p class="vs-titulo" title="{html.escape(imagen["descripcion"])}">'
                f'{html.escape(imagen["titulo"])}</p>')
        st.caption(f"{escapar_md(imagen['autor_nombre'])} · {fecha_local(imagen['fecha'])}")
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            ui.etiqueta_estado(imagen["estado"])
            st.space("stretch")
            if st.button("Ver", icon=":material/open_in_full:", key=f"ver_{imagen['activo_id']}",
                         type="tertiary", help="Ver en grande, con sus datos y la descarga"):
                ver_detalle(imagen)
