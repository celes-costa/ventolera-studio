"""Página Textos (R4, R5, R6, R9).

El redactor escribe o pega un texto, pide a Claude que lo resuma, lo expanda,
lo corrija o proponga variaciones, y compara la propuesta con su versión antes
de aceptarla. Cada versión aceptada queda en el historial; revertir crea una
versión nueva y no borra ninguna. El resto de roles puede leer los textos.

La revisión (bloque 3) sigue la misma disposición que la ficha de la Galería:
una cabecera con el cliente, el paso en que está el texto y el botón que toca
a quien lo mira; el briefing en una franja encima del texto, y los
comentarios al lado, con la actividad automática en otra pestaña (I23).
"""

import zlib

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
            "Nota de briefing", height=90, max_chars=revision.MAX_BRIEFING,
            placeholder="Objetivo, público, tono y palabras que evitar",
            help="Lo que pidió el cliente. Se ve siempre junto al texto y hace falta para "
                 "enviarlo a revisión.")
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


def guardar_manual(activo_id, base_version, clave, texto_actual):
    """Callback de "Guardar como vN": lee lo escrito en el editor al pulsar.

    El botón está siempre a la vista (I25): si no hay cambios, solo avisa.
    """
    if st.session_state.get(clave, "").strip() == texto_actual.strip():
        st.session_state["aviso"] = "No hay cambios que guardar"
        return
    guardar(activo_id, textos.nueva_version(base_version, st.session_state.get(clave, ""),
                                            "manual", usuario),
            f"Guardada la v{base_version + 1}")


def _resumen_lista(texto):
    """Cliente en una línea; debajo, estado, versión y comentarios sin resolver."""
    nombre, color = ui.ESTADOS[texto["estado"]]
    detalle = " ".join(p for p in (f":{color}-badge[{nombre}]", f"v{texto['version_actual']}",
                                   panel_revision.contador(texto)) if p)
    return f"{escapar_md(texto.get('cliente') or 'Sin cliente')}  \n{detalle}"


# --- Cabecera y lista ------------------------------------------------------------

ui.cabecera("Textos", "Escribe o pega un texto y mejóralo con Claude. "
            "Tú decides qué cambios se quedan.", seccion="Estudio")
if config.SIMULAR_BEDROCK:
    st.badge("Modo simulado: Claude no se llama y no hay coste", icon=":material/science:",
             color="violet")

lista = datos.listar_textos()
col_lista, col_texto = st.columns([1.2, 3.3], gap="medium")

with col_lista, st.container(key="tarjeta_lista"):
    if editor and st.button("Nuevo texto", icon=":material/add:", type="primary",
                            width="stretch"):
        nuevo_texto()
    # "Me toca" primero: lo que espera algo de este usuario (I23).
    tocan = [t for t in lista if revision.me_toca(t, usuario)]
    filtro = st.segmented_control(
        "Mostrar", ["me_toca", "todos"], default="me_toca" if tocan else "todos",
        format_func=lambda f: f"Me toca · {len(tocan)}" if f == "me_toca"
        else f"Todos · {len(lista)}",
        key="filtro_textos", label_visibility="collapsed", width="stretch") or "todos"
    buscar = st.text_input("Buscar", placeholder="Buscar por título o cliente",
                           label_visibility="collapsed", icon=":material/search:")
    actual = st.session_state.get("texto_abierto")
    # El texto abierto se queda en la lista aunque deje de tocarte (al aprobarlo,
    # por ejemplo): si no, la pantalla saltaría a otro texto sin avisar.
    base = (lista if filtro == "todos" else
            [t for t in lista if t in tocan or t["activo_id"] == actual])
    filtrados = [t for t in base if buscar.lower() in
                 f"{t['titulo']} {t.get('cliente', '')}".lower()]
    elegido = None
    if not lista:
        st.caption("Todavía no hay textos.")
    elif not filtrados:
        st.caption("Ningún texto coincide con la búsqueda." if buscar else
                   "Ahora mismo no tienes nada pendiente. Mira en Todos.")
    else:
        ids = [t["activo_id"] for t in filtrados]
        por_id = {t["activo_id"]: t for t in filtrados}
        # La clave cambia cuando cambia la lista (texto nuevo o búsqueda). Si no,
        # Streamlit conserva la selección anterior y no abre el texto recién creado.
        elegido = st.radio(
            "Textos", ids, index=ids.index(actual) if actual in ids else 0,
            key=f"lista_textos_{zlib.crc32('|'.join(ids).encode())}",
            format_func=lambda i: (":orange[●] " if por_id[i] in tocan else "")
            + escapar_md(por_id[i]["titulo"]),
            captions=[_resumen_lista(t) for t in filtrados],
            label_visibility="collapsed",
        )
        st.session_state["texto_abierto"] = elegido

# --- Texto abierto -------------------------------------------------------------

with col_texto:
    if elegido is None:
        with st.container(key="lienzo"):
            with st.container(height=380, vertical_alignment="center", border=False):
                st.markdown("### :material/edit_note: Aquí verás el texto abierto")
                if editor:
                    st.markdown(
                        "1. **Crea** un texto con el botón Nuevo texto.\n"
                        "2. **Pide** a Claude que lo resuma, lo amplíe, lo corrija o "
                        "proponga variaciones.\n"
                        "3. **Compara** la propuesta con tu versión y acéptala solo si te "
                        "convence. Todas las versiones quedan en el historial.")
                else:
                    st.markdown("Cuando el equipo de redacción cree textos, podrás leerlos "
                                "y ver su historial desde aquí.")
        st.stop()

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

with col_revision:
    panel_revision.panel_comentarios(activo, usuario)

with col_pieza:
    panel_revision.franja_briefing(activo, usuario)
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
            clave_edicion = f"edicion_{elegido}_{v_actual}"
            editado = st.text_area(
                f"Versión actual (v{v_actual}): escribe aquí para cambiarla", value=texto_actual,
                height=160, max_chars=textos.MAX_CARACTERES, key=clave_edicion)
            cambiado = editado.strip() != texto_actual.strip()
            # El botón de guardar está siempre a la vista, no solo tras editar (I25).
            with st.container(horizontal=True, vertical_alignment="center"):
                st.button(f"Guardar como v{v_actual + 1}", icon=":material/save:",
                          on_click=guardar_manual,
                          args=(elegido, v_actual, clave_edicion, texto_actual))
                st.caption("Tienes cambios sin guardar. Guárdalos antes de pedir una "
                           "propuesta a Claude." if cambiado else
                           "Edita el texto a mano o pide ayuda a Claude aquí debajo.")

            with st.container(key="tarjeta_claude"):
                with st.form(f"claude_{elegido}", border=False):
                    st.markdown("**:material/auto_awesome: Mejorar con Claude**")
                    operacion = st.segmented_control(
                        "Qué quieres hacer", list(textos.OPERACIONES), default="corregir",
                        format_func=lambda o: textos.OPERACIONES[o]["nombre"],
                        help="  \n".join(f"**{d['nombre']}:** {d['ayuda']}"
                                         for d in textos.OPERACIONES.values()))
                    tono = st.text_input("Tono de marca (opcional)", max_chars=200,
                                         placeholder="Por ejemplo: cercano, tuteo, sin tecnicismos")
                    pedir = st.form_submit_button(
                        "Aplicar con Claude", type="primary", icon=":material/auto_awesome:",
                        disabled=cambiado)
                st.caption(f":material/info: {MODELOS_USADOS} · {COSTE_ORIENTATIVO} por "
                           "edición · es una propuesta: no se guarda hasta que la aceptes")

            if pedir:
                operacion = operacion or "corregir"
                nombre = textos.OPERACIONES[operacion]["nombre"].lower()
                try:
                    with st.spinner(f"Claude está trabajando ({nombre})..."):
                        propuesta = textos.editar(texto_actual, operacion, tono, marcas)
                except (textos.ErrorEdicion, ValueError) as error:
                    st.error(str(error), icon=":material/error:")
                else:
                    # Bedrock cobra la propuesta aunque luego se descarte: la apunto ya.
                    datos.registrar_evento(
                        usuario["usuario"], "edicion_propuesta", activo_id=elegido,
                        operacion=operacion, modelo=propuesta.model_id,
                        esfuerzo=propuesta.esfuerzo, tokens_entrada=propuesta.tokens_entrada,
                        tokens_salida=propuesta.tokens_salida, coste_usd=propuesta.coste_usd,
                        segundos=propuesta.segundos)
                    st.session_state["propuesta"] = {
                        "activo_id": elegido, "base_version": v_actual, "tono": tono.strip(),
                        "propuesta": propuesta}

            # --- Propuesta pendiente ---------------------------------------------
            pendiente = st.session_state.get("propuesta")
            if pendiente and pendiente["activo_id"] == elegido:
                propuesta = pendiente["propuesta"]
                with st.container(key="tarjeta_propuesta"):
                    nombre = textos.OPERACIONES[propuesta.operacion]["nombre"]
                    st.html(f'<p class="vs-seccion" style="margin:0">Propuesta de Claude · '
                            f'{nombre}</p>')
                    # El esfuerzo solo se muestra si el modelo lo admite (Haiku 5.5).
                    esfuerzo = ("" if propuesta.esfuerzo == "por defecto" else
                                f"esfuerzo {ESFUERZOS.get(propuesta.esfuerzo, propuesta.esfuerzo)} · ")
                    st.caption(
                        f"{costes.nombre_modelo_texto(propuesta.model_id)} · {esfuerzo}"
                        f"{propuesta.tokens_entrada} tokens de entrada y "
                        f"{propuesta.tokens_salida} de salida · "
                        f"{costes.formato_usd(propuesta.coste_usd)} · "
                        f"{costes.formato_segundos(propuesta.segundos)}")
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
                            quitadas, anadidas = textos.resumen_cambios(texto_actual, texto_nuevo)
                            st.caption(f"{quitadas} palabras quitadas y {anadidas} añadidas · "
                                       f"{len(texto_nuevo)} caracteres (antes "
                                       f"{len(texto_actual)})")
                            st.html(textos.comparar_html(texto_actual, texto_nuevo))
                            for aviso in avisos:
                                st.warning(aviso, icon=":material/warning:")
                            if not avisos:
                                st.caption(":material/check_circle: Cifras, fechas y marcas "
                                           "del original conservadas.")
                            enfoque = textos.ENFOQUES[i] if variaciones and i < 3 else None
                            # La versión nueva parte de la que había al pedir la propuesta.
                            base = pendiente["base_version"]
                            st.button(f"Aceptar como v{base + 1}", type="primary",
                                      icon=":material/check:", key=f"aceptar_{i}",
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
                    if st.button("Descartar la propuesta", icon=":material/close:",
                                 type="tertiary"):
                        datos.registrar_evento(usuario["usuario"], "edicion_descartada",
                                               activo_id=elegido, operacion=propuesta.operacion)
                        st.session_state.pop("propuesta", None)
                        st.rerun()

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
