"""Página Galería (R3, R9, R11).

Muestra las imágenes de todo el equipo, con filtros. Las imágenes están en un
bucket privado: el navegador las carga con URL prefirmadas que caducan a los
15 minutos, así que el enlace no sirve si se comparte fuera.

La ficha de cada imagen tiene la misma disposición que Textos: cabecera con
el cliente, el paso y el botón que toca; encargo del cliente en franja y comentarios al
lado de la imagen. Solo se descarga para publicar una imagen aprobada (R11).
"""

import html

import streamlit as st

from ventolera import auth, costes, datos, estilos, panel_revision, revision, ui
from ventolera.ui import escapar_md
from ventolera.permisos import puede

POR_PAGINA = 16
COLUMNAS = 4

usuario = auth.usuario_actual()
if not puede(usuario["rol"], "ver_galeria"):
    st.error("Tu rol no permite ver la galería.")
    st.stop()


# Al cerrarla se recarga la galería para que las tarjetas muestren el estado nuevo.
@st.dialog("Detalle de la pieza", width="large", on_dismiss="rerun")
def ver_detalle(activo_id):
    """Ventana con la imagen en grande y, al lado, su revisión.

    Lee la pieza en cada recarga de la ventana para enseñar siempre su estado
    actual. Las acciones recargan solo la ventana (ambito "fragment").
    """
    ui.aviso_pendiente()
    imagen = datos.obtener_activo(activo_id)

    def descargar():
        # La URL de descarga se firma en el momento y caduca a los 15 minutos.
        nombre = f"ventolera_{imagen['activo_id'][:8]}.png"
        st.link_button("Descargar para publicar", datos.url_firmada(imagen["s3_key"], nombre),
                       icon=":material/download:", type="primary")

    panel_revision.cabecera_pieza(
        imagen, usuario, titulo=imagen["titulo"], detalle=ui.fecha_local(imagen["fecha"]),
        descarga=descargar if revision.puede_descargar_para_publicar(imagen, usuario)
        else None)
    grande, lado = st.columns([1, 1.1], gap="medium")
    with grande:
        st.image(ui.url_imagen(imagen["s3_key"]))
        # La descripción y los datos técnicos, plegados: los consulta quien los necesita.
        with st.expander("Descripción y datos de generación"):
            st.markdown(escapar_md(imagen["descripcion"]))
            st.markdown(
                f"**Modelo:** {escapar_md(imagen['modelo_nombre'])}  \n"
                f"**Estilo:** {estilos.ESTILOS[imagen['estilo']]['nombre']}  \n"
                f"**Formato:** {imagen['aspecto']} · **Semilla:** {imagen['semilla']}  \n"
                f"**Coste:** {costes.formato_usd(imagen['coste_usd'])}"
            )
            st.markdown("**Prompt enviado al modelo**")
            st.code(imagen["prompt_modelo"], language=None, wrap_lines=True)
            if imagen["negative_prompt"]:
                st.markdown("**Prompt negativo**")
                st.code(imagen["negative_prompt"], language=None, wrap_lines=True)
    with lado:
        panel_revision.franja_briefing(imagen, usuario, ambito="fragment")
        panel_revision.panel_comentarios(imagen, usuario, ambito="fragment")


imagenes = datos.listar_imagenes()
n = len(imagenes)
ui.cabecera("Galería", f"{n} {'imagen' if n == 1 else 'imágenes'} del equipo, de la más reciente "
            "a la más antigua.",
            seccion="Biblioteca")

if not imagenes:
    st.info("Todavía no hay imágenes. Genera la primera desde Generar imagen.",
            icon=":material/photo_library:")
    st.stop()

# Barra de filtros compacta: búsqueda, estado a la vista y el resto en un desplegable.
busqueda, estado, mas = st.columns([2.2, 2.6, 1], vertical_alignment="bottom")
texto = busqueda.text_input("Buscar", placeholder="Buscar por cliente o descripción",
                            label_visibility="collapsed", icon=":material/search:")
cuenta = {e: sum(i["estado"] == e for i in imagenes) for e in ui.ESTADOS}
filtro_estado = estado.pills("Estado", [e for e in ui.ESTADOS if cuenta[e]],
                             selection_mode="multi",
                             format_func=lambda e: f"{ui.ESTADOS[e][0]} · {cuenta[e]}",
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
    if (not texto or texto in f"{i.get('cliente', '')} {i['descripcion']}".lower())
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
        # El estado va encima de la imagen, con su color e icono, para recorrer la
        # galería de un vistazo aunque haya muchas piezas (I30).
        nombre_estado = ui.ESTADOS[imagen["estado"]][0]
        st.html(f'<div class="vs-miniatura"><img src="{html.escape(ui.url_imagen(imagen["s3_key"]))}" '
                f'alt="{html.escape(imagen["descripcion"])}">'
                f'<span class="vs-chip-estado vs-chip-{imagen["estado"]}">{nombre_estado}</span></div>')
        # El cliente hace de título, como en la lista de Textos (I29); debajo, la
        # descripción en una línea (completa al pasar el ratón), autor y fecha.
        cliente = imagen.get("cliente")
        st.html(f'<p class="vs-titulo">{html.escape(cliente)}</p>' if cliente else
                '<p class="vs-titulo vs-sin-cliente">Sin cliente</p>')
        st.html(f'<p class="vs-desc" title="{html.escape(imagen["descripcion"])}">'
                f'{html.escape(imagen["titulo"])}</p>')
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            st.caption(f"{escapar_md(imagen['autor_nombre'].split(' (')[0])} · "
                       f"{ui.fecha_local(imagen['fecha'])[:10]}"
                       + (f" · {panel_revision.contador(imagen)}"
                          if panel_revision.contador(imagen) else ""))
            st.space("stretch")
            if st.button("Ver", icon=":material/open_in_full:", key=f"ver_{imagen['activo_id']}",
                         type="tertiary", help="Ver en grande, con su revisión y comentarios"):
                ver_detalle(imagen["activo_id"])

# Inicio puede pedir que se abra una imagen concreta (lista de pendientes).
abrir = st.session_state.pop("abrir_imagen", None)
if abrir:
    ver_detalle(abrir)
