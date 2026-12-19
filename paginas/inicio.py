"""Página de inicio: saludo con la acción principal del rol, cifras del día y últimas piezas."""

from datetime import datetime

import streamlit as st

from ventolera import auth, config, costes, datos, ui
from ventolera.permisos import MATRIZ, ROLES, puede

usuario = auth.usuario_actual()
rol = usuario["rol"]

nombre_pila = usuario["nombre"].split(" (")[0]
fecha = datetime.now(config.ZONA_HORARIA).strftime("%d/%m/%Y")

# --- Bloque principal: qué puede hacer hoy este rol ---------------------------------
with st.container(key="hero"):
    st.html(f'<p class="vs-seccion" style="color:#8FD3FF">{ROLES[rol]} · {fecha}</p>')
    if puede(rol, "generar_imagen"):
        st.markdown(f"# ¿Qué creamos hoy, {ui.escapar_md(nombre_pila)}?")
        st.markdown("Describe una pieza y en menos de un minuto tendrás la imagen en la galería, "
                    "lista para revisar.")
    elif puede(rol, "aprobar"):
        st.markdown(f"# Hola, {ui.escapar_md(nombre_pila)}")
        st.markdown("Aquí verás las piezas que el equipo envíe a revisión. "
                    "Mientras tanto, puedes repasar la galería.")
    else:
        st.markdown(f"# Hola, {ui.escapar_md(nombre_pila)}")
        st.markdown("Pega un texto y pide a Claude que lo resuma, lo amplíe, lo corrija o "
                    "proponga variaciones. Tú decides qué cambios se quedan.")
    with st.container(horizontal=True, gap="small"):
        if puede(rol, "generar_imagen") and st.button(
                "Generar imagen", icon=":material/auto_awesome:", key="hero_generar"):
            st.switch_page("paginas/generar.py")
        if puede(rol, "editar_texto") and st.button(
                "Editar textos", icon=":material/edit_note:", key="hero_textos"):
            st.switch_page("paginas/textos.py")
        if st.button("Ver la galería", icon=":material/photo_library:", key="hero_galeria"):
            st.switch_page("paginas/galeria.py")

st.space("small")

# --- Cifras del día ------------------------------------------------------------
# Salen de las tablas de activos y eventos; no llaman a Bedrock.
imagenes = datos.listar_imagenes() if puede(rol, "ver_galeria") else []
eventos_hoy = datos.eventos_del_dia()
generadas_hoy = [e for e in eventos_hoy if e["tipo"] == "imagen_generada"]

cifras = []
if puede(rol, "generar_imagen"):
    mias = datos.imagenes_generadas_hoy(usuario["usuario"])
    cifras.append(("Tus imágenes hoy", f"{mias} de {config.LIMITE_IMAGENES_DIA}",
                   "Límite diario por usuario para proteger el presupuesto. "
                   "Las imágenes simuladas no cuentan."))
else:
    cifras.append(("Imágenes del equipo hoy", len(generadas_hoy), None))
cifras.append(("Piezas en la galería", len(imagenes), None))
cifras.append(("En revisión", sum(1 for i in imagenes if i["estado"] == "en_revision"),
               "Se llenará cuando esté el flujo de aprobación."))
if puede(rol, "ver_costes"):
    gasto = datos.gasto_del_dia(eventos_hoy)
    cifras.append(("Gasto en IA hoy", costes.formato_usd(gasto), "Suma de las llamadas de hoy."))

for columna, (etiqueta, valor, ayuda) in zip(st.columns(len(cifras)), cifras):
    columna.metric(etiqueta, valor, help=ayuda, border=True)

# --- Últimas piezas -------------------------------------------------------------
if imagenes:
    st.space("small")
    cabeza, enlace = st.columns([4, 1], vertical_alignment="bottom")
    cabeza.subheader("Últimas piezas", anchor=False)
    with enlace:
        st.page_link("paginas/galeria.py", label="Ver todas", icon=":material/arrow_forward:")
    recientes = st.columns(5)
    for columna, imagen in zip(recientes, imagenes[:5]):
        with columna, st.container(key=f"tarjeta_img_ini_{imagen['activo_id'][:8]}"):
            st.image(ui.url_imagen(imagen["s3_key"]))
            st.caption(ui.escapar_md(datos.titulo_corto(imagen["descripcion"], 24)))

# --- Permisos --------------------------------------------------------------------
nombres = {
    "generar_imagen": "Generar imágenes",
    "ver_textos": "Leer los textos y su historial",
    "ver_galeria": "Ver la galería",
    "descargar": "Descargar imágenes",
    "editar_texto": "Editar textos con Claude",
    "comentar": "Comentar piezas",
    "enviar_a_revision": "Enviar piezas a revisión",
    "aprobar": "Aprobar o rechazar piezas",
    "ver_costes": "Ver el panel de costes",
    "gestionar_usuarios": "Gestionar usuarios",
}
disponibles = {"generar_imagen", "ver_galeria", "descargar", "ver_textos", "editar_texto"}
with st.expander(f"Qué puedes hacer como {ROLES[rol]}", icon=":material/badge:"):
    lineas = []
    for accion, roles in MATRIZ.items():
        if rol in roles:
            extra = "" if accion in disponibles else " · *próximamente*"
            lineas.append(f":material/check: {nombres[accion]}{extra}")
    st.markdown("  \n".join(lineas))
    st.caption("Las imágenes y textos se generan con IA y necesitan revisión humana "
               "antes de publicarse.")
