"""Página Galería (R3).

Muestra las imágenes de todo el equipo, con filtros y descarga. Las imágenes
están en un bucket privado: el navegador las carga con URL prefirmadas que
caducan a los 15 minutos, así que el enlace no sirve si se comparte fuera.
"""

from datetime import datetime

import streamlit as st

from ventolera import auth, config, costes, datos, estilos, ui
from ventolera.ui import escapar_md
from ventolera.permisos import puede

POR_PAGINA = 12

usuario = auth.usuario_actual()
if not puede(usuario["rol"], "ver_galeria"):
    st.error("Tu rol no permite ver la galería.")
    st.stop()


@st.cache_data(ttl=600, show_spinner=False)
def url_ver(s3_key):
    # Firmar una URL no llama a AWS, pero si cambia en cada clic el navegador
    # vuelve a descargar la imagen. La guardo 10 minutos; caduca a los 15.
    return datos.url_firmada(s3_key)


def fecha_local(iso):
    return datetime.fromisoformat(iso).astimezone(config.ZONA_HORARIA).strftime("%d/%m/%Y %H:%M")


ui.cabecera("Galería", "Las imágenes de todo el equipo, de la más reciente a la más antigua.")
imagenes = datos.listar_imagenes()

if not imagenes:
    st.info("Todavía no hay imágenes. Genera la primera desde Generar imagen.",
            icon=":material/photo_library:")
    st.stop()

c1, c2, c3 = st.columns(3)
autores = sorted({i["autor_nombre"] for i in imagenes})
filtro_autor = c1.multiselect("Autor", autores, placeholder="Todos")
filtro_estilo = c2.multiselect("Estilo", list(estilos.ESTILOS),
                               format_func=lambda e: estilos.ESTILOS[e]["nombre"],
                               placeholder="Todos")
filtro_estado = c3.multiselect("Estado", list(ui.ESTADOS),
                               format_func=lambda e: ui.ESTADOS[e][0],
                               placeholder="Todos")

filtradas = [
    i for i in imagenes
    if (not filtro_autor or i["autor_nombre"] in filtro_autor)
    and (not filtro_estilo or i["estilo"] in filtro_estilo)
    and (not filtro_estado or i["estado"] in filtro_estado)
]
st.caption(f"{len(filtradas)} de {len(imagenes)} imágenes")

paginas = max((len(filtradas) - 1) // POR_PAGINA + 1, 1)
pagina = st.segmented_control("Página", range(1, paginas + 1), default=1) if paginas > 1 else 1
pagina = pagina or 1
visibles = filtradas[(pagina - 1) * POR_PAGINA: pagina * POR_PAGINA]

columnas = st.columns(3)
for n, imagen in enumerate(visibles):
    with columnas[n % 3], st.container(border=True):
        st.image(url_ver(imagen["s3_key"]))
        ui.etiqueta_estado(imagen["estado"])
        st.markdown(f"**{escapar_md(imagen['titulo'])}**")
        st.caption(
            f"{escapar_md(imagen['autor_nombre'])} · {fecha_local(imagen['fecha'])} · "
            f"{estilos.ESTILOS[imagen['estilo']]['nombre']}"
        )
        if puede(usuario["rol"], "descargar"):
            # La URL de descarga se firma en el momento y caduca a los 15 minutos.
            nombre = f"ventolera_{imagen['activo_id'][:8]}.png"
            st.link_button("Descargar PNG", datos.url_firmada(imagen["s3_key"], nombre),
                           icon=":material/download:")
        with st.expander("Detalles"):
            st.write(f"**Modelo:** {imagen['modelo_nombre']}")
            st.write(f"**Semilla:** {imagen['semilla']} · **Formato:** {imagen['aspecto']}")
            st.write(f"**Coste:** {costes.formato_usd(imagen['coste_usd'])}")
            st.write("**Prompt enviado al modelo:**")
            st.code(imagen["prompt_modelo"], language=None, wrap_lines=True)
            if imagen["negative_prompt"]:
                st.write("**Prompt negativo:**")
                st.code(imagen["negative_prompt"], language=None, wrap_lines=True)
