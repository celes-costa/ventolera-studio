"""Página Generar imagen (R1, R2, R15).

Streamlit vuelve a ejecutar la página entera con cada clic. Para no repetir
llamadas de pago, Bedrock solo se llama dentro del "if enviado" del
formulario, y el resultado se guarda en st.session_state para seguir
mostrándolo en las siguientes ejecuciones.
"""

import streamlit as st

from ventolera import auth, config, costes, datos, estilos, imagenes, ui
from ventolera.permisos import puede
from ventolera.ui import escapar_md

usuario = auth.usuario_actual()
if not puede(usuario["rol"], "generar_imagen"):
    st.error("Tu rol no permite generar imágenes.")
    st.stop()

FORMATOS_CORTOS = {  # etiqueta corta para los botones; la larga va en la ayuda
    "1:1": "1:1 Post", "4:5": "4:5 Feed", "9:16": "9:16 Stories", "16:9": "16:9 Banner",
    "3:2": "3:2 Foto", "2:3": "2:3 Cartel", "5:4": "5:4", "21:9": "21:9 Web", "9:21": "9:21",
}

usadas = datos.imagenes_generadas_hoy(usuario["usuario"])
quedan = max(config.LIMITE_IMAGENES_DIA - usadas, 0)

titulo, cupo = st.columns([3, 1.2], vertical_alignment="bottom")
with titulo:
    ui.cabecera("Generar imagen",
                "Describe la pieza con detalle. Cada imagen se guarda en la galería como borrador.",
                seccion="Estudio")
with cupo:
    if config.SIMULAR_BEDROCK:
        st.badge("Modo simulado: sin Bedrock ni coste", icon=":material/science:",
                 color="violet")
    else:
        st.caption(f"Hoy te quedan **{quedan} de {config.LIMITE_IMAGENES_DIA}** imágenes")
        st.progress(usadas / config.LIMITE_IMAGENES_DIA if config.LIMITE_IMAGENES_DIA else 1.0)

col_formulario, col_resultado = st.columns([0.9, 1.1], gap="large")

with col_formulario, st.container(key="tarjeta_formulario"):
    # El modo va fuera del formulario para que, al cambiarlo, aparezca o
    # desaparezca el campo de la imagen de referencia.
    modelo = st.segmented_control(
        "Cómo generar", list(costes.MODELOS_IMAGEN), default=costes.MODELO_IMAGEN_DEFECTO,
        format_func=lambda m: costes.MODELOS_IMAGEN[m]["corto"],
        help="  \n".join(f"{m['corto']} ({m['nombre']}, "
                         f"{costes.formato_usd(m['precio_imagen'])}): {m['descripcion']}"
                         for m in costes.MODELOS_IMAGEN.values()),
        width="stretch", key="modo_generacion",
    ) or costes.MODELO_IMAGEN_DEFECTO
    con_referencia = costes.MODELOS_IMAGEN[modelo]["necesita_referencia"]
    with st.form("generar", border=False):
        descripcion = st.text_area(
            "Descripción de la imagen",
            max_chars=imagenes.MAX_CARACTERES,
            height=130,
            placeholder="Fotografía de producto de una botella de horchata artesanal "
                        "sobre una mesa de madera, luz de mañana",
            help="Cuanto más concreta (sujeto, fondo, luz, colores), mejor sale.",
        )
        estilo = st.pills(
            "Estilo", list(estilos.ESTILOS), default=estilos.ESTILO_DEFECTO,
            format_func=lambda e: estilos.ESTILOS[e]["nombre"],
        )
        aspecto = st.pills(
            "Formato", list(imagenes.ASPECTOS), default="1:1",
            format_func=lambda a: FORMATOS_CORTOS[a],
            help="  \n".join(imagenes.ASPECTOS.values()),
        )
        if con_referencia:
            archivo_referencia = st.file_uploader(
                "Imagen de referencia", type=["png", "jpg", "jpeg", "webp"],
                help="Un moodboard o una pieza de la campaña. Se copia su estilo y sus "
                     "colores, no su contenido. No se guarda.",
            )
            fidelidad = st.slider("Parecido al estilo de la referencia", 0.0, 1.0,
                                  imagenes.FIDELIDAD_DEFECTO, 0.1)
        else:
            archivo_referencia, fidelidad = None, imagenes.FIDELIDAD_DEFECTO
        with st.expander("Opciones avanzadas", icon=":material/tune:"):
            semilla = st.number_input(
                "Semilla (0 = al azar)", min_value=0, max_value=imagenes.SEMILLA_MAX, step=1,
                key="semilla",
                help="Con 0 el modelo elige una semilla al azar y te la enseña con el "
                     "resultado. Con la misma descripción, estilo y semilla sale la misma imagen.",
            )
            negativo = st.text_input("Prompt negativo", placeholder="texto, logotipos, personas",
                                     help="Lo que no quieres que aparezca. Mejor en inglés.")
        enviado = st.form_submit_button(
            "Generar imagen", type="primary", icon=":material/auto_awesome:", width="stretch",
            disabled=quedan == 0 and not config.SIMULAR_BEDROCK,
        )

# Los botones de selección se pueden desmarcar: si no hay nada marcado, uso
# el valor por defecto en vez de dar error.
estilo = estilo or "ninguno"
aspecto = aspecto or "1:1"

if enviado:
    error = None
    try:
        if quedan == 0 and not config.SIMULAR_BEDROCK:
            # Se vuelve a comprobar aquí: el botón desactivado no basta.
            datos.registrar_evento(usuario["usuario"], "limite_alcanzado")
            raise ValueError("Has llegado al límite de imágenes de hoy.")
        referencia = (imagenes.preparar_referencia(archivo_referencia.getvalue())
                      if archivo_referencia else None)
        cuerpo = imagenes.construir_peticion(descripcion, estilo, aspecto, semilla, negativo,
                                             modelo=modelo, referencia=referencia,
                                             fidelidad=fidelidad)
        nombre_modelo = costes.MODELOS_IMAGEN[modelo]["nombre"]
        with col_resultado, st.spinner(f"Generando con {nombre_modelo}. "
                                       "Suele tardar entre 20 y 35 segundos..."):
            # Entre la llamada y el guardado no hay ningún elemento de Streamlit,
            # para que un clic a medias no deje una imagen pagada sin guardar.
            resultado = imagenes.generar(cuerpo, modelo)
            if resultado.model_id == costes.MODELO_SIMULADO:
                nombre_modelo = "imagen simulada"
            resultado.png = imagenes.marcar_como_ia(resultado.png, nombre_modelo)
            activo = datos.guardar_imagen(
                usuario, resultado, descripcion=descripcion, estilo=estilo,
                aspecto=aspecto, modelo_nombre=nombre_modelo,
                semilla_aleatoria=int(semilla) == 0,
            )
            st.session_state["ultima_imagen"] = {"png": resultado.png, "activo": activo}
    except ValueError as e:
        error = str(e)
    except imagenes.ImagenFiltrada as e:
        datos.registrar_evento(usuario["usuario"], "imagen_filtrada", modelo=modelo,
                               motivo=str(e), descripcion=descripcion[:300])
        error = ("El filtro de seguridad del modelo ha bloqueado esta imagen. "
                 "Revisa la descripción y prueba otra vez. Queda registrado.")
    except imagenes.ErrorGeneracion as e:
        datos.registrar_evento(usuario["usuario"], "error_bedrock", modelo=modelo,
                               motivo=str(e))
        error = str(e)
    if error:
        col_resultado.error(error, icon=":material/error:")
    else:
        st.session_state["aviso"] = "Imagen guardada en la galería como borrador"
        st.rerun()  # actualiza el contador de imágenes que quedan

with col_resultado, st.container(key="lienzo"):
    ultima = st.session_state.get("ultima_imagen")
    if ultima:
        activo = ultima["activo"]
        st.image(ultima["png"])
        st.markdown(f"**{escapar_md(activo['titulo'])}**")
        with st.container(horizontal=True, gap="small"):
            st.badge(activo["modelo_nombre"], icon=":material/memory:", color="blue")
            st.badge(estilos.ESTILOS[activo["estilo"]]["nombre"], icon=":material/palette:",
                     color="gray")
            al_azar = " (al azar)" if activo.get("semilla_aleatoria") else ""
            st.badge(f"Semilla {activo['semilla']}{al_azar}", icon=":material/casino:",
                     color="gray")
            st.badge(f"{costes.formato_usd(activo['coste_usd'])} · "
                     f"{costes.formato_segundos(activo['segundos'])}",
                     icon=":material/payments:", color="gray")
        with st.container(horizontal=True, gap="small", vertical_alignment="center"):
            st.download_button(
                "Descargar PNG", ultima["png"],
                file_name=f"ventolera_{activo['activo_id'][:8]}.png",
                mime="image/png", icon=":material/download:",
            )
            if activo.get("semilla_aleatoria"):
                # Copia la semilla al formulario para repetir la imagen o probar otro estilo.
                st.button("Usar esta semilla", icon=":material/replay:",
                          on_click=lambda s=activo["semilla"]: st.session_state.update(semilla=s))
            st.page_link("paginas/galeria.py", label="Ver en la galería",
                         icon=":material/photo_library:")
        with st.expander("Prompt enviado al modelo"):
            st.code(activo["prompt_modelo"], language=None, wrap_lines=True)
            st.write("**Prompt negativo:**")
            st.code(activo["negative_prompt"] or "(ninguno)", language=None, wrap_lines=True)
    else:
        with st.container(height=520, horizontal_alignment="center",
                          vertical_alignment="center", border=False):
            st.markdown("## :material/image:")
            st.markdown("**Aquí aparecerá tu imagen**")
            st.caption("Consejo: di el sujeto, el fondo, la luz y los colores. "
                       "Con la misma semilla puedes comparar estilos.")
