"""Página de inicio: resumen del día, accesos directos y últimas piezas."""

from datetime import datetime

import streamlit as st

from ventolera import auth, config, costes, datos, ui
from ventolera.permisos import MATRIZ, ROLES, puede

usuario = auth.usuario_actual()
rol = usuario["rol"]

nombre_pila = usuario["nombre"].split(" (")[0]
fecha = datetime.now(config.ZONA_HORARIA).strftime("%d/%m/%Y")
ui.cabecera(f"Hola, {ui.escapar_md(nombre_pila)}", seccion="Inicio")
with st.container(horizontal=True, vertical_alignment="center", gap="small"):
    st.badge(f"Has entrado como {ROLES[rol]}", icon=":material/badge:", color="blue")
    st.caption(f"{fecha} · Esto es lo que hay hoy en el estudio.")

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
    gasto = sum(float(e.get("coste_usd", 0)) for e in generadas_hoy)
    cifras.append(("Gasto en IA hoy", costes.formato_usd(gasto), "Suma de las llamadas de hoy."))

for columna, (etiqueta, valor, ayuda) in zip(st.columns(len(cifras)), cifras):
    columna.metric(etiqueta, valor, help=ayuda, border=True)

st.space("small")

# --- Accesos directos ----------------------------------------------------------
accesos = []
if puede(rol, "generar_imagen"):
    accesos.append(("paginas/generar.py", ":material/auto_awesome:", "Generar imagen",
                    "Describe la pieza y elige estilo, formato y modelo."))
if puede(rol, "ver_galeria"):
    accesos.append(("paginas/galeria.py", ":material/photo_library:", "Galería",
                    "Todas las imágenes del equipo, con filtros y descarga."))

columnas = st.columns(3)
for n, (columna, (pagina, icono, titulo, texto)) in enumerate(zip(columnas, accesos)):
    with columna, st.container(key=f"tarjeta_acceso_{n}", height="stretch"):
        st.markdown(f"### {icono} {titulo}")
        st.caption(texto)
        st.page_link(pagina, label="Abrir", icon=":material/arrow_forward:")

# --- Últimas piezas -------------------------------------------------------------
if imagenes:
    st.space("small")
    cabeza, enlace = st.columns([4, 1], vertical_alignment="bottom")
    cabeza.markdown("### Últimas piezas")
    with enlace:
        st.page_link("paginas/galeria.py", label="Ver todas", icon=":material/arrow_forward:")
    recientes = st.columns(5)
    for columna, imagen in zip(recientes, imagenes[:5]):
        with columna, st.container(key=f"tarjeta_img_ini_{imagen['activo_id'][:8]}"):
            st.image(ui.url_imagen(imagen["s3_key"]))
            st.caption(ui.escapar_md(datos.titulo_corto(imagen["descripcion"], 34)))

# --- Permisos --------------------------------------------------------------------
nombres = {
    "generar_imagen": "Generar imágenes",
    "ver_galeria": "Ver la galería",
    "descargar": "Descargar imágenes",
    "editar_texto": "Editar textos con Claude",
    "comentar": "Comentar piezas",
    "enviar_a_revision": "Enviar piezas a revisión",
    "aprobar": "Aprobar o rechazar piezas",
    "ver_costes": "Ver el panel de costes",
    "gestionar_usuarios": "Gestionar usuarios",
}
disponibles = {"generar_imagen", "ver_galeria", "descargar"}
with st.expander(f"Qué puedes hacer como {ROLES[rol]}", icon=":material/badge:"):
    lineas = []
    for accion, roles in MATRIZ.items():
        if rol in roles:
            extra = "" if accion in disponibles else " · *próximamente*"
            lineas.append(f":material/check: {nombres[accion]}{extra}")
    st.markdown("  \n".join(lineas))
    st.caption("Las imágenes y textos se generan con IA y necesitan revisión humana "
               "antes de publicarse.")
