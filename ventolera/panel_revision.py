"""Piezas de interfaz del bloque 3: nota de briefing, decisión y comentarios.

Las usan Textos (en la columna derecha) y la ficha de la Galería (dentro de
una ventana). Por eso no abren ventanas propias: Streamlit no permite una
ventana dentro de otra. `ambito` dice qué recargar después de un cambio: la
página entera ("app") o solo la ventana ("fragment").
"""

import zlib

import streamlit as st

from ventolera import datos, revision, ui
from ventolera.permisos import PermisoDenegado, ROLES, puede
from ventolera.ui import escapar_md


def _recargar(ambito, aviso):
    st.session_state["aviso"] = aviso
    st.rerun(scope=ambito)


def _clave(*partes):
    return "_".join(str(zlib.crc32(str(p).encode())) for p in partes)


# --- Nota de briefing -------------------------------------------------------------


def nota_briefing(pieza, usuario, *, ambito="app", con_cliente=False):
    """Tarjeta con lo que pidió el cliente, siempre a la vista (patrón de Jasper).

    La edición se abre en la propia tarjeta y no en un desplegable: un
    desplegable se quedaba abierto tras guardar y tapaba el botón de enviar.
    """
    briefing = (pieza.get("briefing") or "").strip()
    editable = revision.es_autor_o_admin(pieza, usuario)
    clave_edicion = f"editar_briefing_{pieza['activo_id']}"
    editando = editable and st.session_state.get(clave_edicion, False)
    with st.container(key=f"tarjeta_briefing_{pieza['activo_id'][:8]}"):
        st.markdown("**:material/assignment: Nota de briefing**")
        if editando:
            with st.form(f"briefing_{pieza['activo_id']}", border=False):
                cliente = None
                if con_cliente:
                    cliente = st.text_input("Cliente", value=pieza.get("cliente", ""),
                                            max_chars=60)
                nueva = st.text_area(
                    "Qué pidió el cliente", value=briefing, height=120,
                    max_chars=revision.MAX_BRIEFING,
                    placeholder="Objetivo, público, tono y palabras que evitar")
                with st.container(horizontal=True, gap="small"):
                    guardar = st.form_submit_button("Guardar nota", type="primary")
                    cancelar = st.form_submit_button("Cancelar", type="tertiary")
            if cancelar:
                st.session_state[clave_edicion] = False
                st.rerun(scope=ambito)
            if guardar:
                try:
                    datos.guardar_briefing(usuario, pieza, nueva, cliente)
                except (revision.ErrorRevision, PermisoDenegado) as error:
                    st.error(str(error))
                else:
                    st.session_state[clave_edicion] = False
                    _recargar(ambito, "Nota de briefing guardada")
        elif briefing:
            st.markdown(escapar_md(briefing))
        elif editable:
            st.caption("Todavía no hay nota. Escribe qué pidió el cliente: es obligatoria "
                       "para enviar la pieza a revisión.")
        else:
            st.caption("Sin nota de briefing.")
        # El botón va debajo de la nota: en la columna estrecha no cabe junto al título.
        if editable and not editando and st.button(
                "Editar" if briefing else "Escribir la nota", icon=":material/edit:",
                type="tertiary", key=_clave("briefing", pieza["activo_id"])):
            st.session_state[clave_edicion] = True
            st.rerun(scope=ambito)


# --- Estado y decisión ----------------------------------------------------------------


def _linea_estado(pieza):
    estado = pieza["estado"]
    version = pieza.get("version_actual")
    if estado == "en_revision" and pieza.get("enviado"):
        return (f"Enviada por {escapar_md(pieza.get('estado_por_nombre', ''))} el "
                f"{ui.fecha_local(pieza['enviado'])}")
    if estado == "aprobado":
        return (f"Aprobada por {escapar_md(pieza.get('aprobado_por_nombre', ''))} el "
                f"{ui.fecha_local(pieza['aprobado_fecha'])}")
    if estado == "rechazado":
        return (f"{escapar_md(pieza.get('estado_por_nombre', ''))} pidió cambios el "
                f"{ui.fecha_local(pieza['estado_fecha'])}. Mira sus comentarios.")
    if pieza.get("version_aprobada"):
        return (f"La v{pieza['version_aprobada']} estaba aprobada; desde entonces hay "
                "cambios sin revisar.")
    return "Aún no se ha enviado a revisión."


CONFLICTO = ("Esta pieza ha cambiado mientras la mirabas (otra persona la ha movido o "
             "editado), así que no he aplicado tu acción. Aquí ves cómo está ahora.")
AVISOS = {"enviar": "Pieza enviada a revisión", "retirar": "Pieza retirada de revisión",
          "aprobar": "Pieza aprobada", "pedir_cambios": "Cambios pedidos al autor"}


def _aplicar(pieza, usuario, accion, clave_comentario=None):
    """Callback de los botones de decisión.

    Streamlit ejecuta los callbacks antes de volver a leer la pieza, así que
    `pieza` es exactamente la que el usuario tenía en pantalla al pulsar. Si
    otra persona la ha movido mientras tanto, datos.cambiar_estado lo detecta
    y aquí se guarda el aviso de conflicto para enseñarlo (R7).
    """
    comentario = st.session_state.get(clave_comentario, "") if clave_comentario else ""
    clave_error = f"error_revision_{pieza['activo_id']}"
    try:
        datos.cambiar_estado(usuario, pieza, accion, comentario)
    except datos.Conflicto:
        st.session_state[clave_error] = CONFLICTO
        datos.registrar_evento(usuario["usuario"], "conflicto", activo_id=pieza["activo_id"],
                               accion=accion)
    except (revision.ErrorRevision, PermisoDenegado) as error:
        st.session_state[clave_error] = str(error)
    else:
        st.session_state["aviso"] = AVISOS[accion]


def barra_decision(pieza, usuario, *, avisos=()):
    """Estado de la pieza y los botones que tocan a este usuario.

    El aprobador solo ve dos botones, Aprobar y Pedir cambios (patrón de
    GenStudio y Filestage). El autor ve Enviar o Retirar.
    """
    acciones = revision.acciones_posibles(pieza, usuario)
    error = st.session_state.pop(f"error_revision_{pieza['activo_id']}", None)
    with st.container(key=f"tarjeta_estado_{pieza['activo_id'][:8]}"):
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            ui.etiqueta_estado(pieza["estado"])
            if pieza.get("version_actual"):
                st.caption(f"v{pieza['version_actual']}")
        st.caption(_linea_estado(pieza))
        if error:
            st.error(error, icon=":material/sync_problem:" if error == CONFLICTO
                     else ":material/error:")

        if "enviar" in acciones:
            for aviso in avisos:
                st.warning(aviso, icon=":material/warning:")
            sin_nota = not (pieza.get("briefing") or "").strip()
            st.button("Enviar a revisión", type="primary", icon=":material/send:",
                      width="stretch", disabled=sin_nota,
                      key=_clave("enviar", pieza["activo_id"]),
                      help="Añade antes la nota de briefing" if sin_nota else None,
                      on_click=_aplicar, args=(pieza, usuario, "enviar"))
        if "retirar" in acciones:
            st.caption("Mientras está en revisión nadie puede editarla.")
            st.button("Retirar de revisión", icon=":material/undo:", type="tertiary",
                      key=_clave("retirar", pieza["activo_id"]),
                      on_click=_aplicar, args=(pieza, usuario, "retirar"))
        if "aprobar" in acciones:
            clave_comentario = f"comentario_decision_{pieza['activo_id']}"
            with st.form(f"decision_{pieza['activo_id']}", border=False):
                st.text_area(
                    "Comentario", height=76, max_chars=revision.MAX_COMENTARIO,
                    key=clave_comentario,
                    placeholder="Opcional al aprobar, obligatorio al pedir cambios")
                with st.container(horizontal=True, gap="small"):
                    st.form_submit_button("Aprobar", type="primary", width="content",
                                          on_click=_aplicar,
                                          args=(pieza, usuario, "aprobar", clave_comentario))
                    st.form_submit_button("Pedir cambios", width="content", on_click=_aplicar,
                                          args=(pieza, usuario, "pedir_cambios",
                                                clave_comentario))
        elif pieza["estado"] == "en_revision" and not acciones:
            st.caption(":material/hourglass_top: Pendiente de que el aprobador decida.")


# --- Comentarios ----------------------------------------------------------------------


def _un_comentario(comentario, pieza, usuario, ambito):
    version = f" · v{comentario['version']}" if comentario.get("version") else ""
    if comentario["tipo"] == "evento":
        st.caption(f":material/history: **{escapar_md(comentario['autor_nombre'])}** "
                   f"{escapar_md(comentario['texto'])} · "
                   f"{ui.fecha_local(comentario['fecha'])}")
        return
    with st.container(border=True):
        st.caption(f"**{escapar_md(comentario['autor_nombre'])}** · "
                   f"{ROLES.get(comentario['rol'], comentario['rol'])} · "
                   f"{ui.fecha_local(comentario['fecha'])}{version}")
        st.markdown(escapar_md(comentario["texto"]))
        if revision.puede_resolver(comentario, pieza, usuario):
            resuelto = comentario.get("resuelto", False)
            if st.button("Reabrir" if resuelto else "Marcar como resuelto",
                         icon=":material/undo:" if resuelto else ":material/check:",
                         type="tertiary", key=_clave("resolver", comentario["fecha_id"])):
                try:
                    datos.resolver_comentario(usuario, pieza, comentario, not resuelto)
                except PermisoDenegado as error:
                    st.error(str(error))
                else:
                    _recargar(ambito, "Comentario reabierto" if resuelto
                              else "Comentario resuelto")


def hilo_comentarios(pieza, usuario, *, ambito="app"):
    """Conversación y actividad de la pieza, de la más antigua a la más nueva."""
    hilo = datos.listar_comentarios(pieza["activo_id"])
    resueltos = [c for c in hilo if c["tipo"] == "comentario" and c.get("resuelto")]
    a_la_vista = [c for c in hilo if c not in resueltos]
    abiertos = sum(1 for c in a_la_vista if c["tipo"] == "comentario")

    with st.container(key=f"tarjeta_comentarios_{pieza['activo_id'][:8]}"):
        _hilo(pieza, usuario, ambito, a_la_vista, resueltos, abiertos, vacio=not hilo)


def _hilo(pieza, usuario, ambito, a_la_vista, resueltos, abiertos, *, vacio):
    sin_resolver = f" :orange-badge[{abiertos} sin resolver]" if abiertos else ""
    st.markdown(f"**:material/forum: Comentarios**{sin_resolver}")
    if vacio:
        st.caption("Nadie ha comentado todavía.")
    for comentario in a_la_vista:
        _un_comentario(comentario, pieza, usuario, ambito)
    if resueltos:
        with st.expander(f"Resueltos ({len(resueltos)})"):
            for comentario in resueltos:
                _un_comentario(comentario, pieza, usuario, ambito)

    if puede(usuario["rol"], "comentar"):
        with st.form(f"comentar_{pieza['activo_id']}", border=False, clear_on_submit=True):
            texto = st.text_area("Nuevo comentario", height=80,
                                 max_chars=revision.MAX_COMENTARIO,
                                 placeholder="Escribe un comentario para el equipo",
                                 label_visibility="collapsed")
            enviado = st.form_submit_button("Comentar", icon=":material/add_comment:")
        if enviado:
            try:
                datos.comentar(usuario, pieza, texto, pieza.get("version_actual"))
            except (revision.ErrorRevision, PermisoDenegado) as error:
                st.error(str(error))
            else:
                _recargar(ambito, "Comentario publicado")


def contador(pieza):
    """Texto corto para listas: ':material/chat_bubble: 2' o vacío."""
    abiertos = int(pieza.get("comentarios_abiertos") or 0)
    return f":material/chat_bubble: {abiertos}" if abiertos > 0 else ""
