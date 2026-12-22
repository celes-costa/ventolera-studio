"""Página Tablero: todas las piezas del equipo por estado, en columnas (I30).

Responde de un vistazo a "¿cómo va la campaña?": qué está en borrador, qué
espera al aprobador, qué han devuelto con cambios y qué está listo para
publicar. Se filtra por cliente y por tipo. Solo lee: para actuar sobre una
pieza se abre en Textos o en su ficha de la Galería.
"""

import html

import streamlit as st

from ventolera import auth, datos, panel_revision, revision, ui
from ventolera.permisos import puede
from ventolera.ui import escapar_md

usuario = auth.usuario_actual()
rol = usuario["rol"]

if destino := st.session_state.pop("ir_a", None):
    st.switch_page(destino)

ui.cabecera("Tablero", "Todas las piezas del equipo según su estado. Abre una para "
            "revisarla o seguir trabajando en ella.", seccion="Seguimiento")

piezas = [p for p in datos.listar_piezas()
          if p["tipo"] == "texto" or puede(rol, "ver_galeria")]
if not piezas:
    st.info("Todavía no hay piezas. Crea un texto o genera una imagen.",
            icon=":material/view_kanban:")
    st.stop()

clientes = sorted({p.get("cliente") or "Sin cliente" for p in piezas})
with st.container(horizontal=True, vertical_alignment="center", gap="small"):
    cliente = st.selectbox("Cliente", ["Todos los clientes"] + clientes,
                           label_visibility="collapsed", width=260)
    tipo = st.segmented_control("Tipo", ["Todo", "Textos", "Imágenes"], default="Todo",
                                label_visibility="collapsed")
    st.space("stretch")
    solo_mias = st.toggle("Solo lo que me toca")

filtradas = [
    p for p in piezas
    if (cliente == "Todos los clientes" or (p.get("cliente") or "Sin cliente") == cliente)
    and (tipo in (None, "Todo") or (tipo == "Textos") == (p["tipo"] == "texto"))
    and (not solo_mias or revision.me_toca(p, usuario))
]


def abrir(pieza):
    if pieza["tipo"] == "texto":
        st.session_state["texto_abierto"] = pieza["activo_id"]
        st.session_state["ir_a"] = "paginas/textos.py"
    else:
        st.session_state["abrir_imagen"] = pieza["activo_id"]
        st.session_state["ir_a"] = "paginas/galeria.py"


COLUMNAS = [("borrador", "Borrador"), ("rechazado", "Cambios pedidos"),
            ("en_revision", "En revisión"), ("aprobado", "Aprobado")]
for columna, (estado, titulo) in zip(st.columns(4, gap="small"), COLUMNAS):
    grupo = panel_revision.orden_pendientes([p for p in filtradas if p["estado"] == estado])
    with columna, st.container(key=f"columna_tablero_{estado}"):
        st.html(f'<p class="vs-col-titulo"><i class="vs-punto vs-seg-{estado}"></i>'
                f'{titulo}<span>{len(grupo)}</span></p>')
        if not grupo:
            st.caption("Nada por aquí.")
        for pieza in grupo:
            with st.container(key=f"mini_{estado}_{pieza['activo_id'][:8]}"):
                if pieza["tipo"] == "imagen":
                    st.html(f'<img class="vs-mini-img" src="{html.escape(ui.url_imagen(pieza["s3_key"]))}" '
                            f'alt="{html.escape(pieza["descripcion"])}">')
                icono = ":material/edit_note:" if pieza["tipo"] == "texto" else ":material/image:"
                st.markdown(f"{icono} **{escapar_md(panel_revision.titulo_pieza(pieza, 52))}**")
                cliente_p = pieza.get("cliente")
                st.caption((escapar_md(cliente_p) if cliente_p else ":orange[Sin cliente]")
                           + (f" · {panel_revision.contador(pieza)}"
                              if panel_revision.contador(pieza) else ""))
                with st.container(horizontal=True, vertical_alignment="center", gap=None):
                    le_toca = revision.me_toca(pieza, usuario)
                    st.caption(":blue[**Te toca a ti**]" if le_toca
                               else revision.a_quien_le_toca(pieza))
                    st.space("stretch")
                    st.button("Abrir", key=f"tab_{pieza['activo_id']}", type="tertiary",
                              icon=":material/arrow_forward:", on_click=abrir, args=(pieza,))
