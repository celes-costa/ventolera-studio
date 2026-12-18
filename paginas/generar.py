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

ui.cabecera("Generar imagen",
            "Describe la pieza con detalle. La imagen se guarda en la galería como borrador.")

usadas = datos.imagenes_generadas_hoy(usuario["usuario"])
quedan = max(config.LIMITE_IMAGENES_DIA - usadas, 0)
if config.SIMULAR_BEDROCK:
    st.badge("Modo simulado: sin llamadas a Bedrock ni coste", icon=":material/science:",
             color="violet")
else:
    st.badge(f"Hoy te quedan {quedan} de {config.LIMITE_IMAGENES_DIA} imágenes",
             icon=":material/timer:", color="gray" if quedan else "red",
             help="El límite diario protege el presupuesto de la demo.")

col_formulario, col_resultado = st.columns([1, 1], gap="large")

with col_formulario:
    with st.form("generar"):
        descripcion = st.text_area(
            "Descripción de la imagen",
            max_chars=imagenes.MAX_CARACTERES,
            height=140,
            placeholder="Fotografía de producto de una botella de horchata artesanal "
                        "sobre una mesa de madera, luz de mañana",
            help="Cuanto más concreta (sujeto, fondo, luz, colores), mejor sale.",
        )
        modelo = st.radio(
            "Modelo",
            list(costes.MODELOS_IMAGEN),
            format_func=lambda m: (f"{costes.MODELOS_IMAGEN[m]['nombre']} · "
                                   f"{costes.formato_usd(costes.MODELOS_IMAGEN[m]['precio_imagen'])}"),
            captions=[m["descripcion"] for m in costes.MODELOS_IMAGEN.values()],
        )
        c1, c2 = st.columns(2)
        estilo = c1.selectbox(
            "Estilo",
            list(estilos.ESTILOS),
            index=list(estilos.ESTILOS).index(estilos.ESTILO_DEFECTO),
            format_func=lambda e: estilos.ESTILOS[e]["nombre"],
        )
        aspecto = c2.selectbox("Formato", list(imagenes.ASPECTOS),
                               format_func=lambda a: imagenes.ASPECTOS[a])
        semilla = c1.number_input(
            "Semilla (0 = al azar)", min_value=0, max_value=imagenes.SEMILLA_MAX, step=1,
            key="semilla",
            help="Con 0 el modelo elige una semilla al azar y te la enseña con el resultado. "
                 "Con la misma descripción, estilo y semilla sale la misma imagen.",
        )
        negativo = c2.text_input("Prompt negativo", placeholder="texto, logotipos, personas",
                                 help="Lo que no quieres que aparezca. Mejor en inglés.")
        enviado = st.form_submit_button(
            "Generar imagen", type="primary", icon=":material/auto_awesome:",
            disabled=quedan == 0 and not config.SIMULAR_BEDROCK,
        )

if enviado:
    error = None
    try:
        if quedan == 0 and not config.SIMULAR_BEDROCK:
            # Se vuelve a comprobar aquí: el botón desactivado no basta.
            datos.registrar_evento(usuario["usuario"], "limite_alcanzado")
            raise ValueError("Has llegado al límite de imágenes de hoy.")
        cuerpo = imagenes.construir_peticion(descripcion, estilo, aspecto, semilla, negativo)
        nombre_modelo = costes.MODELOS_IMAGEN[modelo]["nombre"]
        with col_resultado, st.spinner(f"Generando con {nombre_modelo}..."):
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
        st.rerun()  # actualiza el contador de imágenes que quedan

with col_resultado:
    ultima = st.session_state.get("ultima_imagen")
    if ultima:
        activo = ultima["activo"]
        st.image(ultima["png"], caption=escapar_md(activo["titulo"]))
        st.download_button(
            "Descargar PNG", ultima["png"], file_name=f"ventolera_{activo['activo_id'][:8]}.png",
            mime="image/png", icon=":material/download:",
        )
        al_azar = " (elegida al azar)" if activo.get("semilla_aleatoria") else ""
        st.caption(
            f"{activo['modelo_nombre']} · {estilos.ESTILOS[activo['estilo']]['nombre']} · "
            f"semilla {activo['semilla']}{al_azar} · {costes.formato_segundos(activo['segundos'])} · "
            f"{costes.formato_usd(activo['coste_usd'])}. Guardada en la galería como borrador."
        )
        if activo.get("semilla_aleatoria"):
            # Copia la semilla al formulario para repetir la imagen o probar otro estilo.
            st.button("Usar esta semilla", icon=":material/replay:", type="tertiary",
                      on_click=lambda s=activo["semilla"]: st.session_state.update(semilla=s))
        with st.expander("Prompt enviado al modelo"):
            st.code(activo["prompt_modelo"], language=None, wrap_lines=True)
            st.write("**Prompt negativo:**")
            st.code(activo["negative_prompt"] or "(ninguno)", language=None, wrap_lines=True)
    else:
        with st.container(border=True, height=420, horizontal_alignment="center",
                          vertical_alignment="center"):
            st.markdown(":material/image: &nbsp;Aquí aparecerá la imagen")
            st.caption("Consejo: sujeto, fondo, luz y colores. Con la misma semilla "
                       "puedes comparar estilos.")
