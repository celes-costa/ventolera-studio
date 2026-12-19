"""Página Textos (R4, R5, R6).

El redactor escribe o pega un texto, pide a Claude que lo resuma, lo expanda,
lo corrija o proponga variaciones, y compara la propuesta con su versión antes
de aceptarla. Cada versión aceptada queda en el historial; revertir crea una
versión nueva y no borra ninguna. El resto de roles puede leer los textos.
"""

import zlib

import streamlit as st

from ventolera import auth, config, costes, datos, textos, ui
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
        cliente = st.text_input("Cliente", max_chars=60, placeholder="Nombre del cliente")
        marcas = st.text_input(
            "Marcas o productos que no se pueden cambiar (opcional)", max_chars=200,
            placeholder="Separados por comas",
            help="La app avisa si una propuesta de Claude los pierde. El cliente ya cuenta.")
        texto = st.text_area("Texto de partida", height=200, max_chars=textos.MAX_CARACTERES)
        if st.form_submit_button("Crear texto", type="primary", width="stretch",
                                 icon=":material/add:"):
            if not titulo.strip() or not texto.strip():
                st.error("Pon al menos el título y el texto.")
                return
            activo = datos.crear_texto(usuario, titulo, cliente, texto, marcas.split(","))
            st.session_state["texto_abierto"] = activo["activo_id"]
            st.session_state["aviso"] = "Texto creado como v1"
            st.rerun()


def guardar(activo_id, version, aviso):
    """Guarda una versión y recarga; si hay conflicto, lo explica."""
    try:
        datos.guardar_version(usuario, activo_id, version)
    except datos.Conflicto:
        st.session_state.pop("propuesta", None)
        st.error("Alguien ha guardado otra versión de este texto mientras tanto, así que "
                 "no he pisado su cambio. Revisa la versión nueva y repite tu edición.",
                 icon=":material/sync_problem:")
        return
    st.session_state.pop("propuesta", None)
    st.session_state["aviso"] = aviso
    st.rerun()


# --- Cabecera y lista ------------------------------------------------------------

ui.cabecera("Textos", "Escribe o pega un texto y mejóralo con Claude. "
            "Tú decides qué cambios se quedan.", seccion="Estudio")
if config.SIMULAR_BEDROCK:
    st.badge("Modo simulado: Claude no se llama y no hay coste", icon=":material/science:",
             color="violet")

lista = datos.listar_textos()
col_lista, col_texto = st.columns([1, 2.4], gap="large")

with col_lista, st.container(key="tarjeta_lista"):
    if editor and st.button("Nuevo texto", icon=":material/add:", type="primary",
                            width="stretch"):
        nuevo_texto()
    buscar = st.text_input("Buscar", placeholder="Buscar por título o cliente",
                           label_visibility="collapsed", icon=":material/search:")
    filtrados = [t for t in lista if buscar.lower() in
                 f"{t['titulo']} {t.get('cliente', '')}".lower()]
    elegido = None
    if not lista:
        st.caption("Todavía no hay textos.")
    elif not filtrados:
        st.caption("Ningún texto coincide con la búsqueda.")
    else:
        ids = [t["activo_id"] for t in filtrados]
        por_id = {t["activo_id"]: t for t in filtrados}
        actual = st.session_state.get("texto_abierto")
        # La clave cambia cuando cambia la lista (texto nuevo o búsqueda). Si no,
        # Streamlit conserva la selección anterior y no abre el texto recién creado.
        elegido = st.radio(
            "Textos", ids, index=ids.index(actual) if actual in ids else 0,
            key=f"lista_textos_{zlib.crc32('|'.join(ids).encode())}",
            format_func=lambda i: escapar_md(por_id[i]["titulo"]),
            captions=[escapar_md(f"{t.get('cliente') or 'Sin cliente'} · v{t['version_actual']}")
                      for t in filtrados],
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

    st.subheader(escapar_md(activo["titulo"]), anchor=False)
    st.caption(
        f"{escapar_md(activo.get('cliente') or 'Sin cliente')} · creado por "
        f"{escapar_md(activo['autor_nombre'])} · v{v_actual} del "
        f"{ui.fecha_local(activo['actualizado'])}")

    pestana_texto, pestana_historial, pestana_comentarios = st.tabs(
        ["Editar" if editor else "Texto", f"Historial ({len(versiones)})", "Comentarios"])

    # --- Editar ----------------------------------------------------------------
    with pestana_texto:
        if not editor:
            with st.container(key="tarjeta_lectura"):
                st.text(texto_actual)
            st.caption("Puedes leer el texto y su historial. Solo redacción lo edita.")
        else:
            editado = st.text_area(
                f"Versión actual (v{v_actual})", value=texto_actual, height=200,
                max_chars=textos.MAX_CARACTERES, key=f"edicion_{elegido}_{v_actual}")
            cambiado = editado.strip() != texto_actual.strip()
            if cambiado:
                with st.container(horizontal=True, vertical_alignment="center"):
                    if st.button(f"Guardar como v{v_actual + 1}", icon=":material/save:"):
                        guardar(elegido, textos.nueva_version(v_actual, editado, "manual", usuario),
                                f"Guardada la v{v_actual + 1}")
                    st.caption("Tienes cambios sin guardar. Guárdalos antes de pedir una "
                               "propuesta a Claude.")

            with st.container(key="tarjeta_claude"):
                with st.form(f"claude_{elegido}", border=False):
                    st.markdown("**Mejorar con Claude**")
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
                            if st.button(f"Aceptar como v{v_actual + 1}", type="primary",
                                         icon=":material/check:", key=f"aceptar_{i}",
                                         disabled=pendiente["base_version"] != v_actual):
                                guardar(elegido, textos.nueva_version(
                                    v_actual, texto_nuevo, propuesta.operacion, usuario,
                                    enfoque=enfoque, tono=pendiente["tono"],
                                    modelo=propuesta.model_id, esfuerzo=propuesta.esfuerzo,
                                    tokens_entrada=propuesta.tokens_entrada,
                                    tokens_salida=propuesta.tokens_salida,
                                    coste_usd=propuesta.coste_usd),
                                    f"Propuesta aceptada como v{v_actual + 1}")
                    if st.button("Descartar la propuesta", icon=":material/close:",
                                 type="tertiary"):
                        datos.registrar_evento(usuario["usuario"], "edicion_descartada",
                                               activo_id=elegido, operacion=propuesta.operacion)
                        st.session_state.pop("propuesta", None)
                        st.rerun()

    # --- Historial ---------------------------------------------------------------
    with pestana_historial:
        st.dataframe(
            [{"Versión": f"v{v['version']}", "Fecha": ui.fecha_local(v["fecha"]),
              "Autor": v["autor_nombre"], "Cambio": textos.etiqueta_origen(v),
              "Coste": costes.formato_usd(v.get("coste_usd", 0))} for v in versiones],
            hide_index=True, width="stretch")

        numeros = [v["version"] for v in versiones]
        if len(numeros) > 1:
            st.markdown("**Comparar dos versiones**")
            izquierda, derecha = st.columns(2)
            antes = izquierda.selectbox("Antes", numeros, index=1, format_func=lambda n: f"v{n}",
                                        key=f"antes_{elegido}")
            despues = derecha.selectbox("Después", numeros, index=0,
                                        format_func=lambda n: f"v{n}", key=f"despues_{elegido}")
            texto_de = {v["version"]: v["texto"] for v in versiones}
            quitadas, anadidas = textos.resumen_cambios(texto_de[antes], texto_de[despues])
            with st.container(key="tarjeta_comparacion"):
                st.caption(f"De v{antes} a v{despues}: {quitadas} palabras quitadas y "
                           f"{anadidas} añadidas")
                st.html(textos.comparar_html(texto_de[antes], texto_de[despues]))

            if editor:
                st.markdown("**Volver a una versión anterior**")
                anteriores = [n for n in numeros if n != v_actual]
                with st.container(horizontal=True, vertical_alignment="bottom"):
                    destino = st.selectbox("Versión", anteriores, format_func=lambda n: f"v{n}",
                                           key=f"revertir_{elegido}")
                    if st.button(f"Revertir a v{destino}", icon=":material/history:"):
                        guardar(elegido, textos.revertir(versiones, destino, v_actual, usuario),
                                f"Creada la v{v_actual + 1} con el texto de la v{destino}")
                st.caption("Revertir no borra nada: crea una versión nueva con el texto antiguo.")
        else:
            st.caption("Cuando haya más de una versión podrás compararlas y revertir.")

    with pestana_comentarios:
        st.info("Los comentarios y la aprobación de piezas llegan en el bloque 3.",
                icon=":material/forum:")
