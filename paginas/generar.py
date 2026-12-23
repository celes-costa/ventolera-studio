"""Página Generar imagen (R1, R2, R14).

Streamlit vuelve a ejecutar la página entera con cada clic. Para no repetir
llamadas de pago, Bedrock solo se llama al enviar el formulario o al pulsar
"Otra variación", y el resultado se guarda en st.session_state para seguir
mostrándolo en las siguientes ejecuciones.

El usuario no elige el servicio de Stability: si sube una imagen de
referencia se usa Style Guide y, si no, Control Structure (ver D18).
"""

import io

import streamlit as st
from PIL import Image

from ventolera import auth, config, costes, datos, estilos, imagenes, revision, ui
from ventolera.permisos import PermisoDenegado, puede
from ventolera.ui import escapar_md

usuario = auth.usuario_actual()
if not puede(usuario["rol"], "generar_imagen"):
    st.error("Tu rol no permite generar imágenes.")
    st.stop()

ESTRUCTURA = "us.stability.stable-image-control-structure-v1:0"
GUIA = "us.stability.stable-image-style-guide-v1:0"

# Los seis formatos que más usa la agencia. Los otros tres que admite la API
# (3:2, 5:4, 9:21) se quitaron de la pantalla porque casi no se usan (I12).
FORMATOS = {
    "1:1": "Post 1:1", "4:5": "Feed 4:5", "9:16": "Stories 9:16",
    "16:9": "Banner 16:9", "2:3": "Cartel 2:3", "21:9": "Web 21:9",
}

EJEMPLOS = {
    "Producto": "Botella de horchata artesanal sobre una mesa de madera clara, "
                "luz de mañana, fondo de huerta desenfocado",
    "Lifestyle": "Grupo de amigos brindando con horchata en una terraza junto al mar "
                 "al atardecer, ambiente de verano",
    "Cartel": "Ilustración para un festival de música en la playa, palmeras, sol "
              "grande y colores cálidos",
}

HISTORIAL_MAX = 6


def usar_ejemplo():
    """Copia el ejemplo elegido en la descripción y deja las píldoras sin marcar."""
    elegido = st.session_state.get("ejemplo")
    if elegido:
        st.session_state["descripcion"] = EJEMPLOS[elegido]
    st.session_state["ejemplo"] = None


def miniatura(png):
    imagen = Image.open(io.BytesIO(png))
    imagen.thumbnail((320, 320))
    salida = io.BytesIO()
    imagen.convert("RGB").save(salida, format="JPEG", quality=85)
    return salida.getvalue()


def enviar_a_revision(activo):
    """Callback de "Enviar a revisión" en el resultado: mismo flujo que en la galería."""
    try:
        pieza = datos.obtener_activo(activo["activo_id"])
        datos.cambiar_estado(usuario, pieza, "enviar")
    except (datos.Conflicto, revision.ErrorRevision, PermisoDenegado) as error:
        st.session_state["aviso"] = f"No se ha podido enviar: {error}"
    else:
        activo["estado"] = "en_revision"
        st.session_state["aviso"] = "Imagen enviada a revisión"


@st.dialog("Completar y enviar a revisión")
def completar_y_enviar(activo_id):
    """Pide lo que falta (cliente y encargo) y envía la imagen sin salir de Generar (I29)."""
    pieza = datos.obtener_activo(activo_id)
    with st.form("completar_y_enviar", border=False):
        cliente = st.text_input("Cliente", value=pieza.get("cliente", ""), max_chars=60,
                                placeholder="Nombre del cliente")
        encargo = st.text_area("Qué pidió el cliente", value=pieza.get("briefing", ""),
                               max_chars=revision.MAX_BRIEFING, height=110,
                               placeholder="Objetivo, público, tono y palabras que evitar",
                               help=revision.AYUDA_ENCARGO)
        if st.form_submit_button("Guardar y enviar a revisión", type="primary",
                                 icon=":material/send:", width="stretch"):
            if not cliente.strip() or not encargo.strip():
                st.error("Pon el cliente y lo que pidió: el aprobador lo usa para juzgar la imagen.")
                return
            try:
                datos.guardar_briefing(usuario, pieza, encargo, cliente)
                datos.cambiar_estado(usuario, datos.obtener_activo(activo_id), "enviar")
            except (datos.Conflicto, revision.ErrorRevision, PermisoDenegado) as error:
                st.error(f"No se ha podido enviar: {error}")
                return
            st.session_state["aviso"] = "Imagen enviada a revisión"
            st.rerun()


def generar_y_guardar(peticion, zona):
    """Llama al modelo, guarda la imagen y la deja en la sesión.

    Devuelve un mensaje de error para el usuario, o None si todo fue bien.
    """
    modelo = GUIA if peticion["referencia"] else ESTRUCTURA
    estado = None
    try:
        if quedan == 0 and not config.SIMULAR_BEDROCK:
            # Se vuelve a comprobar aquí: el botón desactivado no basta.
            datos.registrar_evento(usuario["usuario"], "limite_alcanzado")
            raise ValueError("Has llegado al límite de imágenes de hoy.")
        cuerpo = imagenes.construir_peticion(
            peticion["descripcion"], peticion["estilo"], peticion["aspecto"],
            peticion["semilla"], peticion["negativo"], modelo=modelo,
            referencia=peticion["referencia"], fidelidad=peticion["fidelidad"])
        nombre_modelo = costes.MODELOS_IMAGEN[modelo]["nombre"]
        with zona, st.status("Generando la imagen...", expanded=True) as estado:
            st.write(f":material/send: Enviada a Amazon Bedrock ({nombre_modelo}).")
            st.write(":material/hourglass_top: Suele tardar entre 10 y 45 segundos.")
            # Entre la llamada y el guardado no hay ningún elemento de Streamlit,
            # para que un clic a medias no deje una imagen pagada sin guardar.
            resultado = imagenes.generar(cuerpo, modelo)
            if resultado.model_id == costes.MODELO_SIMULADO:
                nombre_modelo = "imagen simulada"
            resultado.png = imagenes.marcar_como_ia(resultado.png, nombre_modelo)
            activo = datos.guardar_imagen(
                usuario, resultado, descripcion=peticion["descripcion"],
                estilo=peticion["estilo"], aspecto=peticion["aspecto"],
                modelo_nombre=nombre_modelo, semilla_aleatoria=int(peticion["semilla"]) == 0,
                cliente=peticion.get("cliente", ""), briefing=peticion.get("briefing", ""),
            )
            estado.update(label="Imagen lista", state="complete")
    except (ValueError, imagenes.ImagenFiltrada, imagenes.ErrorGeneracion) as e:
        # Que el cuadro de progreso no se quede en "Generando..." (I15).
        if estado is not None:
            estado.update(label="No se ha podido generar la imagen", state="error",
                          expanded=False)
        return _mensaje_fallo(e, modelo, peticion)

    st.session_state["ultima_imagen"] = {"png": resultado.png, "activo": activo}
    st.session_state["ultima_peticion"] = peticion
    historial = st.session_state.setdefault("historial", [])
    historial.insert(0, {"miniatura": miniatura(resultado.png), "activo": activo})
    del historial[HISTORIAL_MAX:]
    return None


def _mensaje_fallo(e, modelo, peticion):
    """Registra el fallo y devuelve el mensaje para el usuario."""
    if isinstance(e, ValueError):
        return str(e)
    if isinstance(e, imagenes.ImagenFiltrada):
        datos.registrar_evento(usuario["usuario"], "imagen_filtrada", modelo=modelo,
                               motivo=str(e), descripcion=peticion["descripcion"][:300])
        # El filtro de Stability a veces bloquea descripciones inofensivas
        # (le pasó a un vaso de horchata en estilo anime, I15).
        return ("El filtro de seguridad del modelo ha bloqueado esta imagen y no cuenta "
                "para tu límite diario. A veces bloquea descripciones inofensivas: prueba "
                "con otra semilla o cambiando alguna palabra. Queda registrado.")
    datos.registrar_evento(usuario["usuario"], "error_bedrock", modelo=modelo, motivo=str(e))
    return str(e)


# --- Cabecera ---------------------------------------------------------------

usadas = datos.imagenes_generadas_hoy(usuario["usuario"])
quedan = max(config.LIMITE_IMAGENES_DIA - usadas, 0)

titulo, cupo = st.columns([3, 1.2], vertical_alignment="bottom")
with titulo:
    ui.cabecera("Generar imagen",
                "Describe la pieza, elige estilo y formato, y pulsa Generar. "
                "Cada imagen se guarda en la galería como borrador.",
                seccion="Estudio")
with cupo:
    if config.SIMULAR_BEDROCK:
        st.badge("Modo simulado: sin Bedrock ni coste", icon=":material/science:",
                 color="violet")
    else:
        st.caption(f"Hoy te quedan **{quedan} de {config.LIMITE_IMAGENES_DIA}** imágenes")
        st.progress(usadas / config.LIMITE_IMAGENES_DIA if config.LIMITE_IMAGENES_DIA else 1.0)

col_formulario, col_resultado = st.columns([0.9, 1.1], gap="large")

# --- Formulario ---------------------------------------------------------------

with col_formulario, st.container(key="tarjeta_formulario"):
    # Fuera del formulario para que un clic rellene la descripción al momento.
    st.pills("¿Sin ideas? Empieza con un ejemplo", list(EJEMPLOS), key="ejemplo",
             on_change=usar_ejemplo)
    with st.form("generar", border=False):
        descripcion = st.text_area(
            "1. Describe la imagen",
            key="descripcion",
            max_chars=imagenes.MAX_CARACTERES,
            height=110,
            placeholder="Qué sale, dónde, con qué luz y colores. Por ejemplo: botella de "
                        "horchata sobre una mesa de madera, luz de mañana",
        )
        estilo = st.pills(
            "2. Estilo", list(estilos.ESTILOS), default=estilos.ESTILO_DEFECTO,
            format_func=lambda e: estilos.ESTILOS[e]["nombre"],
        )
        aspecto = st.pills(
            "3. Formato", list(FORMATOS), default="1:1",
            format_func=lambda a: FORMATOS[a],
        )
        # Paso 4 (I26): con cliente y encargo la imagen se puede enviar a revisión
        # nada más generarla, sin ir a la galería.
        cliente = st.text_input("4. Cliente (opcional)", max_chars=60, key="cliente_imagen",
                                placeholder="Nombre del cliente; también puedes ponerlo luego")
        briefing = st.text_area("Qué pidió el cliente", max_chars=revision.MAX_BRIEFING,
                                help=revision.AYUDA_ENCARGO,
                                key="briefing_imagen", height=68,
                                placeholder="Objetivo, público, tono y palabras que evitar")
        with st.expander("Copiar el estilo de una imagen (opcional)",
                         icon=":material/palette:"):
            archivo_referencia = st.file_uploader(
                "Imagen de referencia", type=["png", "jpg", "jpeg", "webp"],
                help="Un moodboard o una pieza de la campaña. Se copia su estilo y sus "
                     "colores, no su contenido. No se guarda.",
            )
            fidelidad = st.slider("Cuánto se parece al estilo de la referencia", 0.0, 1.0,
                                  imagenes.FIDELIDAD_DEFECTO, 0.1)
        with st.expander("Opciones avanzadas", icon=":material/tune:"):
            semilla = st.number_input(
                "Semilla (0 = al azar)", min_value=0, max_value=imagenes.SEMILLA_MAX, step=1,
                key="semilla",
                help="Con la misma descripción, estilo y semilla sale la misma imagen. "
                     "Sirve para comparar estilos.",
            )
            negativo = st.text_input("Lo que no quieres que salga (prompt negativo)",
                                     placeholder="people, logo",
                                     help="Mejor en inglés. Siempre se añade "
                                          f"\"{estilos.NEGATIVO_BASE}\".")
        enviado = st.form_submit_button(
            "Generar imagen", type="primary", icon=":material/auto_awesome:", width="stretch",
            disabled=quedan == 0 and not config.SIMULAR_BEDROCK,
        )
    precio = costes.formato_usd(costes.MODELOS_IMAGEN[ESTRUCTURA]["precio_imagen"])
    st.caption(f":material/info: {precio} por imagen · de 10 a 45 s · "
               "la imagen lleva la marca \"Generado con IA\"")

# --- Generación -----------------------------------------------------------------

generada, error = False, None
if enviado:
    try:
        referencia = (imagenes.preparar_referencia(archivo_referencia.getvalue())
                      if archivo_referencia else None)
    except ValueError as e:
        error = str(e)
    else:
        generada = True
        error = generar_y_guardar({
            # Los botones de selección se pueden desmarcar: uso el valor por defecto.
            "descripcion": descripcion, "estilo": estilo or "ninguno",
            "aspecto": aspecto or "1:1", "semilla": int(semilla), "negativo": negativo,
            "referencia": referencia, "fidelidad": fidelidad, "cliente": cliente,
            "briefing": briefing,
        }, col_resultado)
elif st.session_state.pop("pedir_variacion", False) and "ultima_peticion" in st.session_state:
    # Misma petición con otra semilla al azar.
    generada = True
    error = generar_y_guardar({**st.session_state["ultima_peticion"], "semilla": 0},
                              col_resultado)

if error:
    col_resultado.error(error, icon=":material/error:")
elif generada:
    # Recargo para actualizar el contador de imágenes y mostrar el aviso.
    st.session_state["aviso"] = "Imagen guardada en la galería como borrador"
    st.rerun()

# --- Resultado ------------------------------------------------------------------

# Si acaba de fallar, no enseño la imagen anterior junto al error: confundía (I15).
ultima = None if error else st.session_state.get("ultima_imagen")
# Borde discontinuo mientras está vacío; tarjeta normal cuando ya hay imagen.
with col_resultado, st.container(key="tarjeta_resultado" if ultima else "lienzo"):
    if error:
        st.caption("Corrige lo que dice el aviso y vuelve a pulsar Generar imagen. "
                   "Tus imágenes anteriores siguen en la galería.")
    elif ultima:
        # Releo la pieza: puede haber cambiado de estado mientras tanto (aprobada, por ejemplo).
        guardada = datos.obtener_activo(ultima["activo"]["activo_id"]) or {}
        activo = {**ultima["activo"], **guardada}
        st.image(ultima["png"])
        al_azar = " (al azar)" if activo.get("semilla_aleatoria") else ""
        st.caption(
            f"{escapar_md(activo['modelo_nombre'])} · "
            f"{estilos.ESTILOS[activo['estilo']]['nombre']} · {activo['aspecto']} · "
            f"semilla {activo['semilla']}{al_azar} · "
            f"{costes.formato_usd(activo['coste_usd'])} · "
            f"{costes.formato_segundos(activo['segundos'])}"
        )
        # Siguiente paso (I26): la imagen ya está en la galería como borrador; lo
        # normal es enviarla a revisión. El botón de descarga solo sale cuando está
        # aprobada, como en el resto de la app (R11).
        with st.container(horizontal=True, gap="small", vertical_alignment="center"):
            ui.etiqueta_estado(activo["estado"])
            st.caption({"borrador": "Guardada en la galería.",
                        "en_revision": "Enviada: ahora le toca al aprobador.",
                        "aprobado": "Aprobada: lista para publicar.",
                        "rechazado": "Te han pedido cambios: míralos en la galería."}
                       [activo["estado"]])
        falta = revision.falta_para_enviar(activo)
        with st.container(horizontal=True, gap="small", vertical_alignment="center"):
            if activo["estado"] == "borrador" and not falta:
                st.button("Enviar a revisión", icon=":material/send:", type="primary",
                          on_click=enviar_a_revision, args=(activo,))
            elif revision.puede_descargar_para_publicar(activo, usuario):
                # Como en Textos y la galería: solo se descarga lo aprobado (R11).
                st.download_button(
                    "Descargar para publicar", ultima["png"],
                    file_name=f"ventolera_{activo['activo_id'][:8]}.png", mime="image/png",
                    icon=":material/download:", type="primary", on_click="ignore")
            elif activo["estado"] == "borrador" and st.button(
                    "Completar y enviar", icon=":material/send:", type="primary",
                    help=f"Falta {falta}. Lo pones aquí mismo y se envía."):
                completar_y_enviar(activo["activo_id"])
            st.button("Otra variación", icon=":material/refresh:",
                      help="La misma descripción, estilo y formato con otra semilla.",
                      on_click=lambda: st.session_state.update(pedir_variacion=True),
                      disabled=quedan == 0 and not config.SIMULAR_BEDROCK)
            # Copia la semilla al formulario para repetir la imagen con otro estilo.
            st.button("Fijar semilla", icon=":material/push_pin:", type="tertiary",
                      help="Pone esta semilla en Opciones avanzadas para comparar estilos.",
                      on_click=lambda s=activo["semilla"]: st.session_state.update(semilla=s))
        if activo["estado"] == "borrador" and falta:
            st.caption(f"Para enviarla a revisión falta {falta}.")
        with st.expander("Prompt enviado al modelo"):
            st.code(activo["prompt_modelo"], language=None, wrap_lines=True)
            st.write("**Prompt negativo:**")
            st.code(activo["negative_prompt"] or "(ninguno)", language=None, wrap_lines=True)
    else:
        with st.container(height=470, vertical_alignment="center", border=False):
            st.markdown("### :material/auto_awesome: Tu imagen aparecerá aquí")
            st.markdown(
                "1. **Describe** qué quieres ver: sujeto, lugar, luz y colores.\n"
                "2. **Elige** un estilo y el formato de la pieza.\n"
                "3. **Genera**. En menos de un minuto tendrás la imagen y quedará "
                "guardada en la galería.\n"
                "4. **Envíala a revisión**. Si indicas el cliente y lo que pidió, puedes "
                "hacerlo desde aquí mismo."
            )
            st.caption("Si quieres que se parezca a una campaña, sube una imagen en "
                       "\"Copiar el estilo de una imagen\".")

    historial = st.session_state.get("historial", [])
    if len(historial) > 1:
        st.html('<p class="vs-seccion" style="margin:.5rem 0 0">En esta sesión</p>')
        miniaturas = st.columns(HISTORIAL_MAX)
        for columna, pieza in zip(miniaturas, historial):
            columna.image(pieza["miniatura"])
        st.page_link("paginas/galeria.py", label="Ver todas en la galería",
                     icon=":material/photo_library:")
