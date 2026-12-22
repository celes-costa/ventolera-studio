"""Piezas de interfaz del bloque 3: cabecera de la pieza, encargo y comentarios.

Las usan Textos y la ficha de la Galería (dentro de una ventana), con la
misma disposición en las dos: cabecera arriba con el paso y el botón que
toca, encargo del cliente en una franja y comentarios al lado. No abren ventanas
propias: Streamlit no permite una ventana dentro de otra. `ambito` dice qué recargar después de un cambio: la
página entera ("app") o solo la ventana ("fragment").
"""

import html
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


# --- Cabecera de la pieza -------------------------------------------------------------

PASOS = ("Borrador", "En revisión", "Aprobado")
_PASO_ACTUAL = {"borrador": 0, "en_revision": 1, "rechazado": 1, "aprobado": 2}


def pasos_html(estado):
    """Los tres pasos del flujo con el actual resaltado (como el seguimiento de un pedido).

    "Cambios pedidos" ocupa el segundo paso en rojo: la pieza vuelve al autor.
    """
    actual = _PASO_ACTUAL[estado]
    partes = []
    for i, nombre in enumerate(PASOS):
        if estado == "rechazado" and i == 1:
            clase, marca, nombre = "pedido", "!", "Cambios pedidos"
        elif i < actual or estado == "aprobado":
            clase, marca = "hecho", "✓"
        elif i == actual:
            clase, marca = "ahora", str(i + 1)
        else:
            clase, marca = "falta", str(i + 1)
        partes.append(f'<span class="vs-paso {clase}"><i>{marca}</i>{nombre}</span>')
        if i < len(PASOS) - 1:
            hecha = i < actual or estado == "aprobado"
            partes.append(f'<span class="vs-linea{" ok" if hecha else ""}"></span>')
    return f'<div class="vs-pasos">{"".join(partes)}</div>'


def _linea_estado(pieza):
    estado = pieza["estado"]
    if estado == "en_revision" and pieza.get("enviado"):
        if pieza.get("estado_fecha", pieza["enviado"]) != pieza["enviado"]:
            return (f"{escapar_md(pieza.get('estado_por_nombre', ''))} deshizo la aprobación el "
                    f"{ui.fecha_local(pieza['estado_fecha'])}. Vuelve a estar en revisión.")
        return (f"Enviada por {escapar_md(pieza.get('estado_por_nombre', ''))} el "
                f"{ui.fecha_local(pieza['enviado'])}. Mientras está en revisión nadie la edita.")
    if estado == "aprobado":
        version = f"la v{pieza['version_aprobada']}" if pieza.get("version_aprobada") else "la"
        return (f"{escapar_md(pieza.get('aprobado_por_nombre', ''))} aprobó {version} el "
                f"{ui.fecha_local(pieza['aprobado_fecha'])}")
    if estado == "rechazado":
        texto = (f"{escapar_md(pieza.get('estado_por_nombre', ''))} pidió cambios el "
                 f"{ui.fecha_local(pieza['estado_fecha'])}. Los tienes en Comentarios.")
        if pieza.get("tipo") == "imagen":
            texto += (" Las imágenes no tienen versiones: genera otra con los cambios y "
                      "envíala como pieza nueva.")
        return texto
    if pieza.get("version_aprobada"):
        return (f"La v{pieza['version_aprobada']} estaba aprobada; desde entonces hay "
                "cambios sin revisar.")
    return ""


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
        st.session_state.pop(f"pidiendo_cambios_{pieza['activo_id']}", None)
        datos.registrar_evento(usuario["usuario"], "conflicto", activo_id=pieza["activo_id"],
                               accion=accion)
    except (revision.ErrorRevision, PermisoDenegado) as error:
        st.session_state[clave_error] = str(error)
    else:
        st.session_state.pop(f"pidiendo_cambios_{pieza['activo_id']}", None)
        st.session_state["aviso"] = AVISOS[accion]


def _marcar(clave, valor):
    st.session_state[clave] = valor


def cabecera_pieza(pieza, usuario, *, titulo, detalle, avisos=(), descarga=None):
    """Tarjeta de arriba: qué pieza es, en qué paso está, a quién le toca y su botón.

    Junta lo que antes eran tres tarjetas (briefing, estado y decisión) para
    que no haya que buscar. Solo enseña los botones de quien tiene el turno:
    el aprobador ve Aprobar y Pedir cambios; el autor, Enviar o Retirar.
    `descarga` es una función que pinta el botón de descargar para publicar.
    """
    activo_id = pieza["activo_id"]
    acciones = revision.acciones_posibles(pieza, usuario)
    error = st.session_state.pop(f"error_revision_{activo_id}", None)
    clave_pidiendo = f"pidiendo_cambios_{activo_id}"
    pidiendo = "pedir_cambios" in acciones and st.session_state.get(clave_pidiendo, False)
    le_toca, frase = revision.turno(pieza, usuario)
    if usuario["rol"] == "administrador" and acciones and not le_toca:
        # El administrador puede mover piezas ajenas: que no parezca que solo espera.
        frase += " · puedes actuar como administrador"
    nombre_version = (f"la v{pieza['version_actual']}" if pieza.get("version_actual")
                      else "la imagen")

    with st.container(key=f"tarjeta_cabecera_{activo_id[:8]}"):
        izquierda, derecha = st.columns([1.35, 1], vertical_alignment="center")
        with izquierda:
            st.subheader(escapar_md(titulo), anchor=False)
            cliente = (pieza.get("cliente") or "").strip()
            cliente = (f"<b>{html.escape(cliente)}</b>" if cliente
                       else '<span class="falta">Sin cliente</span>')
            st.html(f'<p class="vs-meta">{cliente} · {html.escape(pieza["autor_nombre"])} · '
                    f'{html.escape(detalle)}</p>' + pasos_html(pieza["estado"]))
        with derecha:
            st.html(f'<p class="vs-turno{" toca" if le_toca else ""}">{html.escape(frase)}</p>')
            with st.container(horizontal=True, horizontal_alignment="right", gap="small"):
                if "retirar" in acciones:
                    st.button("Retirar de revisión", icon=":material/undo:",
                              key=_clave("retirar", activo_id),
                              on_click=_aplicar, args=(pieza, usuario, "retirar"))
                if "enviar" in acciones:
                    falta = revision.falta_para_enviar(pieza)
                    st.button("Enviar a revisión", type="primary", icon=":material/send:",
                              disabled=bool(falta), key=_clave("enviar", activo_id),
                              help=f"Falta {falta}" if falta else None,
                              on_click=_aplicar, args=(pieza, usuario, "enviar"))
                if "aprobar" in acciones and not pidiendo:
                    st.button("Pedir cambios", key=_clave("pedir", activo_id),
                              on_click=_marcar, args=(clave_pidiendo, True))
                    st.button(f"Aprobar {nombre_version}", type="primary",
                              icon=":material/check:", key=_clave("aprobar", activo_id),
                              on_click=_aplicar, args=(pieza, usuario, "aprobar"))
                if descarga:
                    descarga()
            if "enviar" in acciones and revision.falta_para_enviar(pieza):
                st.caption(f"Para enviarla falta {revision.falta_para_enviar(pieza)}: "
                           "añádelo en Encargo del cliente.")

        linea = _linea_estado(pieza)
        if linea:
            st.caption(linea)
        if error:
            st.error(error, icon=":material/sync_problem:" if error == CONFLICTO
                     else ":material/error:")
        if "enviar" in acciones:
            for aviso in avisos:
                st.warning(aviso, icon=":material/warning:")
        if pidiendo:
            clave_comentario = f"comentario_cambios_{activo_id}"
            with st.form(f"pedir_cambios_{activo_id}", border=False):
                st.text_area("Qué hay que cambiar", height=90, max_chars=revision.MAX_COMENTARIO,
                             key=clave_comentario,
                             placeholder="El autor lo verá en Comentarios. Por ejemplo: falta "
                                         "la llamada a la acción con el enlace")
                with st.container(horizontal=True, gap="small"):
                    st.form_submit_button("Enviar la petición de cambios", type="primary",
                                          on_click=_aplicar,
                                          args=(pieza, usuario, "pedir_cambios",
                                                clave_comentario))
                    st.form_submit_button("Cancelar", type="tertiary",
                                          on_click=_marcar, args=(clave_pidiendo, False))


# --- Franja del encargo (briefing) -----------------------------------------------------------


def franja_briefing(pieza, usuario, *, ambito="app"):
    """Lo que pidió el cliente (el briefing), en la columna de la revisión.

    Aquí también se edita el cliente: los dos hacen falta para enviar a revisión.
    Está siempre plegado y el formulario solo se abre con "Añadir encargo" o
    "Editar", para que al escribir la pieza no haya dos botones de guardar a la
    vista (I29). Si falta algo, el botón destaca y lo dice.
    """
    briefing = (pieza.get("briefing") or "").strip()
    cliente_actual = (pieza.get("cliente") or "").strip()
    editable = revision.puede_editar_encargo(pieza, usuario)
    clave_edicion = f"editar_briefing_{pieza['activo_id']}"
    incompleta = (bool(revision.falta_para_enviar(pieza))
                  and pieza["estado"] in ("borrador", "rechazado"))
    editando = editable and st.session_state.get(clave_edicion, False)
    with st.container(key=f"franja_briefing_{pieza['activo_id'][:8]}"):
        if editando:
            st.markdown("**:material/assignment: Encargo del cliente**",
                        help=revision.AYUDA_ENCARGO)
            with st.form(f"briefing_{pieza['activo_id']}", border=False):
                cliente = st.text_input("Cliente", value=cliente_actual, max_chars=60,
                                        placeholder="Nombre del cliente")
                nueva = st.text_area(
                    "Qué pidió el cliente", value=briefing, height=110,
                    max_chars=revision.MAX_BRIEFING,
                    placeholder="Objetivo, público, tono y palabras que evitar")
                with st.container(horizontal=True, gap="small"):
                    guardar = st.form_submit_button("Guardar encargo", type="primary",
                                                    icon=":material/save:")
                    cancelar = st.form_submit_button("Cancelar", type="tertiary")
            if cancelar:
                st.session_state[clave_edicion] = False
                st.rerun(scope=ambito)
            if guardar:
                try:
                    datos.guardar_briefing(usuario, pieza, nueva, cliente)
                except (revision.ErrorRevision, PermisoDenegado, datos.Conflicto) as error:
                    st.error(str(error))
                else:
                    st.session_state[clave_edicion] = False
                    _recargar(ambito, "Encargo guardado")
            return
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            st.markdown("**:material/assignment: Encargo del cliente**", width="stretch",
                        help=revision.AYUDA_ENCARGO)
            if editable:
                vacio = not briefing and not cliente_actual
                if st.button("Añadir encargo" if vacio else "Editar",
                             icon=":material/add:" if vacio else ":material/edit:",
                             type="primary" if incompleta else "secondary", width="content",
                             help="Editar el encargo y el cliente",
                             key=_clave("briefing", pieza["activo_id"])):
                    st.session_state[clave_edicion] = True
                    st.rerun(scope=ambito)
        if briefing:
            st.markdown(escapar_md(briefing))
        elif not editable:
            st.caption("El autor aún no ha escrito qué pidió el cliente.")
        falta = revision.falta_para_enviar(pieza)
        if editable and falta:
            st.caption(f":orange[Falta {falta}: hace falta para enviar la pieza a revisión.]")


# --- Comentarios y actividad ---------------------------------------------------------


def _un_comentario(comentario, pieza, usuario, ambito):
    version = f" · v{comentario['version']}" if comentario.get("version") else ""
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


def panel_comentarios(pieza, usuario, *, ambito="app"):
    """Comentarios de las personas y, en otra pestaña, la actividad automática.

    Antes iban mezclados en un solo hilo y los avisos ("envió la v1...")
    tapaban los comentarios de verdad.
    """
    hilo = datos.listar_comentarios(pieza["activo_id"])
    comentarios = [c for c in hilo if c["tipo"] == "comentario"]
    eventos = [c for c in hilo if c["tipo"] == "evento"]
    abiertos = [c for c in comentarios if not c.get("resuelto")]
    resueltos = [c for c in comentarios if c.get("resuelto")]
    with st.container(key=f"tarjeta_comentarios_{pieza['activo_id'][:8]}"):
        # Pestañas y no un selector: caben en la columna estrecha y no recargan la página.
        pestana_comentarios, pestana_actividad = st.tabs(
            [f"Comentarios ({len(comentarios)})", f"Actividad ({len(eventos)})"])
        with pestana_actividad:
            if not eventos:
                st.caption("Todavía no ha pasado nada con esta pieza.")
            for evento in reversed(eventos):   # lo último, arriba
                st.caption(f":material/history: **{escapar_md(evento['autor_nombre'])}** "
                           f"{escapar_md(evento['texto'])} · {ui.fecha_local(evento['fecha'])}")
        with pestana_comentarios:
            _comentarios(pieza, usuario, ambito, comentarios, abiertos, resueltos)


def _comentarios(pieza, usuario, ambito, comentarios, abiertos, resueltos):
    """Pestaña de comentarios: abiertos, resueltos plegados y caja para comentar."""
    if abiertos:
        st.markdown(f":orange-badge[{len(abiertos)} sin resolver]")
    if not comentarios:
        st.caption("Nadie ha comentado todavía.")
    for comentario in abiertos:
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


# --- Fila de una pieza en las listas (Inicio y Textos) ------------------------------

def titulo_pieza(pieza, maximo=70):
    """Título para listas: el de un texto, o el principio de la descripción de una imagen."""
    return datos.titulo_corto(pieza.get("titulo") or "Sin título", maximo)


def fila_pieza(pieza, usuario, *, on_click, clave, mostrar_tipo=False):
    """Una fila: qué pieza es, para qué cliente, su estado, a quién le toca y Abrir.

    La comparten Inicio (textos e imágenes juntos) y la lista de Textos, para que
    una pieza se vea igual en los dos sitios (I29). La franja de color de la
    izquierda y la etiqueta con icono dicen el estado de un vistazo (I30).
    """
    le_toca = revision.me_toca(pieza, usuario)
    with st.container(key=f"fila_{clave}_{pieza['estado']}_{pieza['activo_id'][:8]}",
                      horizontal=True, vertical_alignment="center", gap="medium"):
        with st.container(width="stretch", gap=None):
            icono = ""
            if mostrar_tipo:
                icono = (":material/edit_note: " if pieza["tipo"] == "texto"
                         else ":material/image: ")
            st.markdown(f"{icono}**{escapar_md(titulo_pieza(pieza))}**")
            cliente = pieza.get("cliente")
            detalle = [escapar_md(cliente) if cliente else ":orange[Sin cliente]"]
            if pieza.get("version_actual"):
                detalle.append(f"v{pieza['version_actual']}")
            if contador(pieza):
                detalle.append(contador(pieza))
            st.caption(" · ".join(detalle))
        with st.container(width=230, gap=None):
            st.markdown(ui.badge_estado(pieza["estado"]))
            st.caption(":blue[**Te toca a ti**]" if le_toca else revision.a_quien_le_toca(pieza))
        st.caption(ui.fecha_local(pieza.get("actualizado") or pieza["fecha"]), width=120)
        st.button("Abrir", icon=":material/arrow_forward:",
                  key=f"abrir_{clave}_{pieza['activo_id']}", on_click=on_click,
                  args=(pieza,), width=100, type="primary" if le_toca else "tertiary")


def orden_pendientes(piezas):
    """Primero lo devuelto con cambios, luego lo que espera decisión (lo más antiguo
    antes) y al final los borradores."""
    prioridad = {"rechazado": 0, "en_revision": 1, "borrador": 2}
    return sorted(piezas, key=lambda p: (prioridad.get(p["estado"], 3),
                                         p.get("enviado") or p.get("actualizado") or p["fecha"]))
