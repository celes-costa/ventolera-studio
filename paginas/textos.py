"""Página Textos (R4, R5, R6, R9).

El redactor escribe o pega un texto, pide a Claude que lo resuma, lo expanda,
lo corrija o proponga variaciones, y compara la propuesta con su versión antes
de aceptarla. Cada versión aceptada queda en el historial; revertir crea una
versión nueva y no borra ninguna. El resto de roles puede leer los textos.

La revisión (bloque 3) sigue la misma disposición que la ficha de la Galería:
una cabecera con el cliente, el paso en que está el texto y el botón que toca
a quien lo mira; el texto a la izquierda y, al lado, el encargo del cliente y
los comentarios, con la actividad automática en otra pestaña (I23, I29).
"""


import streamlit as st

from ventolera import auth, config, costes, datos, panel_revision, revision, textos, ui
from ventolera.permisos import puede
from ventolera.ui import escapar_md

usuario = auth.usuario_actual()
if not puede(usuario["rol"], "ver_textos"):
    st.error("Tu rol no permite ver los textos.")
    st.stop()
editor = puede(usuario["rol"], "editar_texto")
ESFUERZOS = {"low": "bajo", "medium": "medio"}

# Coste orientativo de una edición, con los tokens medios de la batería de R5
# y el modelo de cada operación. La app guarda los tokens reales de cada edición.
_rango = costes.rango_coste_texto(config.modelo_texto)
if _rango:
    COSTE_ORIENTATIVO = (f"entre {costes.formato_usd(_rango[0])} y "
                         f"{costes.formato_usd(_rango[1])}")
else:
    COSTE_ORIENTATIVO = "menos de 0,01 USD"
# Qué modelo hace qué, para decirlo en la pantalla.
if config.MODELO_CORREGIR != config.MODELO_TEXTO:
    MODELOS_USADOS = (f"Corregir usa {costes.nombre_modelo_texto(config.MODELO_CORREGIR)}; "
                      f"el resto, {costes.nombre_modelo_texto(config.MODELO_TEXTO)}")
else:
    MODELOS_USADOS = f"Usa {costes.nombre_modelo_texto(config.MODELO_TEXTO)}"


@st.dialog("Nuevo texto")
def nuevo_texto():
    with st.form("nuevo_texto", border=False):
        titulo = st.text_input("Título", max_chars=80,
                               placeholder="Post de Instagram, campaña de verano")
        cliente = st.text_input("Cliente", max_chars=60, placeholder="Nombre del cliente",
                                help="Hace falta para enviarlo a revisión.")
        marcas = st.text_input(
            "Marcas o productos que no se pueden cambiar (opcional)", max_chars=200,
            placeholder="Separados por comas",
            help="La app avisa si una propuesta de Claude los pierde. El cliente ya cuenta.")
        texto = st.text_area("Texto de partida", height=200, max_chars=textos.MAX_CARACTERES)
        briefing = st.text_area(
            "Qué pidió el cliente", height=90, max_chars=revision.MAX_BRIEFING,
            placeholder="Objetivo, público, tono y palabras que evitar",
            help=revision.AYUDA_ENCARGO + " Se ve junto al texto y hace falta para enviarlo "
                 "a revisión.")
        if st.form_submit_button("Crear texto", type="primary", width="stretch",
                                 icon=":material/add:"):
            if not titulo.strip() or not cliente.strip() or not texto.strip():
                st.error("Pon el título, el cliente y el texto.")
                return
            activo = datos.crear_texto(usuario, titulo, cliente, texto, marcas.split(","),
                                       briefing)
            st.session_state["texto_abierto"] = activo["activo_id"]
            st.session_state["aviso"] = "Texto creado como v1"
            st.rerun()


def guardar(activo_id, version, aviso):
    """Callback de los botones que guardan una versión.

    Streamlit ejecuta el callback antes de volver a leer el texto, así que
    `version` se prepara con la versión que el usuario tenía delante al pulsar.
    Si otra persona ha guardado mientras tanto, la escritura condicional lo
    detecta (R7): no se pisa su cambio y el texto del usuario no se pierde.
    """
    st.session_state.pop("propuesta", None)
    try:
        datos.guardar_version(usuario, activo_id, version)
    except revision.ErrorRevision as error:
        st.session_state["error_texto"] = (str(error), version["texto"])
    except datos.Conflicto:
        st.session_state["error_texto"] = (
            "Alguien ha guardado otra versión de este texto mientras tanto, así que no he "
            "pisado su cambio. Revisa la versión nueva y, si hace falta, repite tu edición.",
            version["texto"])
        datos.registrar_evento(usuario["usuario"], "conflicto", activo_id=activo_id,
                               version=version["version"])
    else:
        st.session_state["aviso"] = aviso


def descartar_propuesta(activo_id, operacion, clave, texto_base):
    """Callback de Descartar: quita la propuesta y devuelve al editor lo que había,
    también lo que no estaba guardado (I31)."""
    datos.registrar_evento(usuario["usuario"], "edicion_descartada", activo_id=activo_id,
                           operacion=operacion)
    st.session_state.pop("propuesta", None)
    st.session_state[clave] = texto_base


def guardar_manual(activo_id, base_version, clave, texto_actual):
    """Callback de "Guardar texto como vN": lee lo escrito en el editor al pulsar.

    El botón está siempre a la vista (I25): si no hay cambios, solo avisa.
    """
    if st.session_state.get(clave, "").strip() == texto_actual.strip():
        st.session_state["aviso"] = "No hay cambios que guardar"
        return
    guardar(activo_id, textos.nueva_version(base_version, st.session_state.get(clave, ""),
                                            "manual", usuario),
            f"Guardada la v{base_version + 1}")


# --- Cabecera y lista ------------------------------------------------------------

ui.cabecera("Textos", "Escribe o pega un texto y mejóralo con Claude. "
            "Tú decides qué cambios se quedan.", seccion="Estudio")
if config.SIMULAR_BEDROCK:
    st.badge("Modo simulado: Claude no se llama y no hay coste", icon=":material/science:",
             color="violet")

lista = datos.listar_textos()
elegido = st.session_state.get("texto_abierto")
if elegido not in {t["activo_id"] for t in lista}:
    elegido = None


def _abrir(activo_id):
    st.session_state["texto_abierto"] = activo_id


def _volver():
    st.session_state.pop("texto_abierto", None)
    st.session_state.pop("propuesta", None)


def _abrir_pieza(pieza):
    _abrir(pieza["activo_id"])


# --- Lista de textos (pantalla de entrada) ---------------------------------------
# Al entrar no hay ningún texto abierto: primero se ve qué hay y a quién le toca,
# como en una bandeja de entrada, y se abre el que se quiera (I26).
if elegido is None:
    with st.container(horizontal=True, vertical_alignment="center"):
        buscar = st.text_input("Buscar", placeholder="Buscar por título o cliente",
                               label_visibility="collapsed", icon=":material/search:",
                               width=360)
        st.space("stretch")
        if editor and st.button("Nuevo texto", icon=":material/add:", type="primary"):
            nuevo_texto()
    # Con muchos textos, un filtro por estado con el número de cada uno (I30).
    cuenta = {e: sum(t["estado"] == e for t in lista) for e in ui.ESTADOS}
    filtro_estado = st.pills(
        "Estado", [e for e in ui.ESTADOS if cuenta[e]], selection_mode="single",
        format_func=lambda e: f"{ui.ESTADOS[e][0]} · {cuenta[e]}",
        label_visibility="collapsed") if lista else None
    filtrados = [t for t in lista if buscar.lower() in
                 f"{t['titulo']} {t.get('cliente', '')}".lower()
                 and (not filtro_estado or t["estado"] == filtro_estado)]
    tuyos = panel_revision.orden_pendientes(
        [t for t in filtrados if revision.me_toca(t, usuario)])
    orden = {"rechazado": 0, "en_revision": 1, "borrador": 2, "aprobado": 3}
    resto = sorted((t for t in filtrados if t not in tuyos),
                   key=lambda t: orden[t["estado"]])
    if not lista:
        with st.container(key="lienzo"):
            st.markdown("### :material/edit_note: Todavía no hay textos")
            if editor:
                st.markdown(
                    "1. **Crea** un texto con el botón Nuevo texto.\n"
                    "2. **Pide** a Claude que lo resuma, lo amplíe, lo corrija o "
                    "proponga variaciones.\n"
                    "3. **Compara** la propuesta con tu versión y acéptala solo si te "
                    "convence. Todas las versiones quedan en el historial.")
            else:
                st.markdown("Cuando el equipo de redacción cree textos, podrás leerlos "
                            "y comentarlos desde aquí.")
    elif not filtrados:
        st.caption("Ningún texto coincide con la búsqueda.")
    for clave, titulo, grupo, vacio in (
            ("tarjeta_bandeja_tuyos", "Esperan algo de ti", tuyos,
             "Ahora mismo ningún texto espera nada de ti."),
            ("tarjeta_bandeja_resto", "Otros textos", resto, None)):
        if not filtrados or (not grupo and vacio is None):
            continue
        with st.container(key=clave):
            st.markdown(f"**{titulo}** · {len(grupo)}")
            if not grupo:
                st.caption(vacio)
            # La lista larga se corta en 6 y se despliega a petición (I30).
            ver_todo = clave == "tarjeta_bandeja_tuyos" or st.session_state.get("ver_todos_textos")
            visibles = grupo if ver_todo else grupo[:6]
            for n, texto in enumerate(visibles):
                if n:
                    st.divider()
                panel_revision.fila_pieza(texto, usuario, on_click=_abrir_pieza, clave="t")
            if len(visibles) < len(grupo):
                st.button(f"Ver los {len(grupo) - len(visibles)} restantes",
                          icon=":material/expand_more:", type="tertiary",
                          on_click=lambda: st.session_state.update(ver_todos_textos=True))
    st.stop()

# --- Texto abierto -------------------------------------------------------------

with st.container():
    st.button("Volver a la lista", icon=":material/arrow_back:", type="tertiary",
              on_click=_volver)
    activo = next(t for t in lista if t["activo_id"] == elegido)
    versiones = datos.listar_versiones(elegido)
    v_actual = activo["version_actual"]
    texto_actual = activo["texto_actual"]
    marcas = activo.get("marcas", []) + ([activo["cliente"]] if activo.get("cliente") else [])
    en_revision = activo["estado"] == "en_revision"
    # Mientras el aprobador lo revisa, nadie lo edita (ni siquiera redacción).
    editable = editor and not en_revision

    # Antes de enviar, los mismos controles de R5: datos del texto inicial que faltan.
    inicial = versiones[-1]["texto"] if versiones else texto_actual
    avisos = [a.replace("del original", "del texto inicial")
              for a in textos.revisar(inicial, texto_actual, "manual", marcas)]

    def descargar():
        st.download_button(
            "Descargar para publicar", texto_actual,
            file_name=f"ventolera_{elegido[:8]}_v{v_actual}.txt", mime="text/plain",
            icon=":material/download:", type="primary", on_click="ignore")

    panel_revision.cabecera_pieza(
        activo, usuario, titulo=activo["titulo"],
        detalle=f"v{v_actual} · {ui.fecha_local(activo['actualizado'])}", avisos=avisos,
        descarga=descargar if revision.puede_descargar_para_publicar(activo, usuario)
        else None)
    col_pieza, col_revision = st.columns([1.55, 1], gap="medium")

# El texto y Claude a la izquierda; encargo y comentarios a la derecha, como en la
# ficha de imagen de la Galería (I29).
with col_revision:
    panel_revision.franja_briefing(activo, usuario)
    panel_revision.panel_comentarios(activo, usuario)

with col_pieza:
    error_texto = st.session_state.pop("error_texto", None)
    if error_texto:
        st.error(error_texto[0], icon=":material/sync_problem:")
        with st.expander("Tu texto, que no se ha guardado"):
            st.code(error_texto[1], language=None, wrap_lines=True)
    pestana_texto, pestana_historial = st.tabs(
        [":material/edit: Editar" if editable else ":material/article: Texto",
         f":material/history: Historial ({len(versiones)})"])

    # --- Editar ----------------------------------------------------------------
    with pestana_texto:
        if not editable:
            with st.container(key="tarjeta_lectura"):
                st.text(texto_actual)
        else:
            # Zona de edición (I31): una sola tarjeta con la barra de Claude arriba,
            # el texto en medio y Guardar abajo. Claude trabaja sobre lo que hay en el
            # editor (también lo no guardado), así no hay que guardar antes de pedirle
            # nada. Solo hay un botón principal a la vez: Guardar cuando hay cambios,
            # Aceptar cuando hay una propuesta.
            clave_edicion = f"edicion_{elegido}_{v_actual}"
            clave_tono = f"tono_{elegido}"
            pendiente = st.session_state.get("propuesta")
            if pendiente and pendiente["activo_id"] != elegido:
                pendiente = None
            pedir = None
            if not pendiente:
                with st.container(key="tarjeta_editor"):
                    with st.container(key="barra_claude", gap="small"):
                        with st.container(horizontal=True, vertical_alignment="center"):
                            st.markdown(
                                "**:material/auto_awesome: Mejorar con Claude**", width="content",
                                help="Claude escribe una propuesta sobre lo que hay en el editor "
                                     f"y tú decides si se queda. {MODELOS_USADOS}. Cada "
                                     f"propuesta cuesta {COSTE_ORIENTATIVO}.")
                            st.space("stretch")
                            tono_actual = st.session_state.get(clave_tono, "")
                            with st.popover(
                                    f"Tono: {tono_actual[:22]}…" if len(tono_actual) > 22
                                    else f"Tono: {tono_actual}" if tono_actual
                                    else "Tono de marca", icon=":material/tune:", type="tertiary"):
                                st.text_input(
                                    "Tono de marca (opcional)", max_chars=200, key=clave_tono,
                                    placeholder="Por ejemplo: cercano, tuteo, sin tecnicismos",
                                    help="Claude lo tiene en cuenta en todas las propuestas de "
                                         "este texto.")
                        with st.container(horizontal=True, gap="small"):
                            for op, datos_op in textos.OPERACIONES.items():
                                if st.button(datos_op["nombre"], icon=datos_op["icono"],
                                             key=f"claude_{op}", help=datos_op["ayuda"],
                                             width="stretch"):
                                    pedir = op
                    editado = st.text_area(
                        f"Texto (v{v_actual})", value=texto_actual, height=170,
                        max_chars=textos.MAX_CARACTERES, key=clave_edicion,
                        label_visibility="collapsed")
                    cambiado = editado.strip() != texto_actual.strip()
                    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
                        if cambiado:
                            st.caption(":orange[:material/edit: Cambios sin guardar]")
                        else:
                            st.caption(f"v{v_actual} guardada · escribe en el texto o pide "
                                       "ayuda a Claude")
                        st.space("stretch")
                        if cambiado:
                            st.button("Deshacer", icon=":material/undo:", type="tertiary",
                                      on_click=lambda c=clave_edicion, t=texto_actual:
                                      st.session_state.update({c: t}))
                        st.button(f"Guardar como v{v_actual + 1}", icon=":material/save:",
                                  type="primary" if cambiado else "secondary",
                                  disabled=not cambiado, on_click=guardar_manual,
                                  args=(elegido, v_actual, clave_edicion, texto_actual))

            if pedir:
                nombre = textos.OPERACIONES[pedir]["nombre"].lower()
                tono = st.session_state.get(clave_tono, "")
                try:
                    with st.spinner(f"Claude está trabajando ({nombre})..."):
                        propuesta = textos.editar(editado, pedir, tono, marcas)
                except (textos.ErrorEdicion, ValueError) as error:
                    st.error(str(error), icon=":material/error:")
                else:
                    # Bedrock cobra la propuesta aunque luego se descarte: la apunto ya.
                    datos.registrar_evento(
                        usuario["usuario"], "edicion_propuesta", activo_id=elegido,
                        operacion=pedir, modelo=propuesta.model_id,
                        esfuerzo=propuesta.esfuerzo, tokens_entrada=propuesta.tokens_entrada,
                        tokens_salida=propuesta.tokens_salida, coste_usd=propuesta.coste_usd,
                        segundos=propuesta.segundos)
                    st.session_state["propuesta"] = {
                        "activo_id": elegido, "base_version": v_actual, "tono": tono.strip(),
                        "texto_base": editado, "propuesta": propuesta}
                    st.rerun()

            # --- Propuesta pendiente ---------------------------------------------
            # Ocupa el sitio del editor: se ve qué cambia y se acepta o se descarta.
            if pendiente:
                propuesta = pendiente["propuesta"]
                base_texto = pendiente.get("texto_base", texto_actual)
                with st.container(key="tarjeta_propuesta"):
                    nombre = textos.OPERACIONES[propuesta.operacion]["nombre"]
                    # El esfuerzo solo se muestra si el modelo lo admite (Haiku 5.5).
                    esfuerzo = ("" if propuesta.esfuerzo == "por defecto" else
                                f"esfuerzo {ESFUERZOS.get(propuesta.esfuerzo, propuesta.esfuerzo)} · ")
                    with st.container(horizontal=True, vertical_alignment="center"):
                        st.markdown(f"**:material/auto_awesome: Propuesta de Claude · {nombre}**",
                                    width="content")
                        st.space("stretch")
                        # Coste y modelo a la vista (evidencia de AI First), tokens al pasar
                        # el ratón para no cargar la tarjeta.
                        st.caption(
                            f"{costes.nombre_modelo_texto(propuesta.model_id)} · "
                            f"{costes.formato_usd(propuesta.coste_usd)} · "
                            f"{costes.formato_segundos(propuesta.segundos)}",
                            help=f"{esfuerzo}{propuesta.tokens_entrada} tokens de entrada y "
                                 f"{propuesta.tokens_salida} de salida", width="content")
                    if pendiente["base_version"] != v_actual:
                        st.warning("El texto ha cambiado desde que pediste esta propuesta. "
                                   "Descártala y pide otra sobre la versión actual.")
                    variaciones = len(propuesta.textos) > 1
                    zonas = (st.tabs(textos.ENFOQUES[:len(propuesta.textos)]
                                     if len(propuesta.textos) <= 3 else
                                     [f"Variación {i + 1}" for i in range(len(propuesta.textos))])
                             if variaciones else [st.container()])
                    for i, (zona, texto_nuevo, avisos) in enumerate(
                            zip(zonas, propuesta.textos, propuesta.avisos)):
                        with zona:
                            quitadas, anadidas = textos.resumen_cambios(base_texto, texto_nuevo)
                            st.caption(f"En :red[rojo tachado], lo que quita; en "
                                       f":green[verde], lo que añade · {quitadas} palabras "
                                       f"quitadas y {anadidas} añadidas · {len(texto_nuevo)} "
                                       f"caracteres (antes {len(base_texto)})")
                            st.html(textos.comparar_html(base_texto, texto_nuevo))
                            for aviso in avisos:
                                st.warning(aviso, icon=":material/warning:")
                            if not avisos:
                                st.caption(":material/check_circle: Cifras, fechas y marcas "
                                           "del original conservadas.")
                            enfoque = textos.ENFOQUES[i] if variaciones and i < 3 else None
                            # La versión nueva parte de la que había al pedir la propuesta.
                            base = pendiente["base_version"]
                            with st.container(horizontal=True, gap="small"):
                                st.button(
                                    f"Aceptar como v{base + 1}" + (f" ({enfoque.lower()})"
                                                                   if enfoque else ""),
                                    type="primary", icon=":material/check:", key=f"aceptar_{i}",
                                    disabled=base != v_actual, on_click=guardar, args=(
                                        elegido, textos.nueva_version(
                                            base, texto_nuevo, propuesta.operacion, usuario,
                                            enfoque=enfoque, tono=pendiente["tono"],
                                            modelo=propuesta.model_id,
                                            esfuerzo=propuesta.esfuerzo,
                                            tokens_entrada=propuesta.tokens_entrada,
                                            tokens_salida=propuesta.tokens_salida,
                                            coste_usd=propuesta.coste_usd),
                                        f"Propuesta aceptada como v{base + 1}"))
                                st.button("Descartar", icon=":material/close:",
                                          type="tertiary", key=f"descartar_{i}",
                                          on_click=descartar_propuesta,
                                          args=(elegido, propuesta.operacion, clave_edicion,
                                                base_texto))

    # --- Historial ---------------------------------------------------------------
    with pestana_historial:
        aprobada = activo.get("version_aprobada")
        st.dataframe(
            [{"Versión": f"v{v['version']}" + (" · aprobada" if v["version"] == aprobada else ""),
              "Fecha": ui.fecha_local(v["fecha"]),
              "Autor": v["autor_nombre"], "Cambio": textos.etiqueta_origen(v),
              "Coste": costes.formato_usd(v.get("coste_usd", 0))} for v in versiones],
            hide_index=True, width="stretch")

        numeros = [v["version"] for v in versiones]
        if len(numeros) > 1:
            st.markdown("**Comparar dos versiones**")
            # Si hubo una versión aprobada, la comparación empieza por ella: así se ve
            # qué ha cambiado desde que el aprobador la dio por buena.
            base = (numeros.index(aprobada) if aprobada in numeros and aprobada != v_actual
                    else 1)
            if base != 1:
                st.caption(f"Empieza comparando con la v{aprobada}, la última aprobada.")
            izquierda, derecha = st.columns(2)
            antes = izquierda.selectbox("Antes", numeros, index=base,
                                        format_func=lambda n: f"v{n}",
                                        key=f"antes_{elegido}_{aprobada}")
            despues = derecha.selectbox("Después", numeros, index=0,
                                        format_func=lambda n: f"v{n}", key=f"despues_{elegido}")
            texto_de = {v["version"]: v["texto"] for v in versiones}
            quitadas, anadidas = textos.resumen_cambios(texto_de[antes], texto_de[despues])
            with st.container(key="tarjeta_comparacion"):
                st.caption(f"De v{antes} a v{despues}: {quitadas} palabras quitadas y "
                           f"{anadidas} añadidas")
                st.html(textos.comparar_html(texto_de[antes], texto_de[despues]))

            if editable:
                st.markdown("**Volver a una versión anterior**")
                anteriores = [n for n in numeros if n != v_actual]
                with st.container(horizontal=True, vertical_alignment="bottom"):
                    destino = st.selectbox("Versión", anteriores, format_func=lambda n: f"v{n}",
                                           key=f"revertir_{elegido}")
                    st.button(f"Revertir a v{destino}", icon=":material/history:",
                              on_click=guardar, args=(
                                  elegido, textos.revertir(versiones, destino, v_actual, usuario),
                                  f"Creada la v{v_actual + 1} con el texto de la v{destino}"))
                st.caption("Revertir no borra nada: crea una versión nueva con el texto antiguo.")
        else:
            st.caption("Cuando haya más de una versión podrás compararlas y revertir.")
