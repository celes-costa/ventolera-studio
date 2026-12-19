"""Página de inicio: saludo, lo que espera algo de ti, cifras del día y registro."""

import csv
import io
from datetime import datetime

import streamlit as st

from ventolera import auth, config, costes, datos, panel_revision, revision, ui
from ventolera.permisos import MATRIZ, ROLES, puede

usuario = auth.usuario_actual()
rol = usuario["rol"]

if destino := st.session_state.pop("ir_a", None):
    st.switch_page(destino)

nombre_pila = usuario["nombre"].split(" (")[0]
fecha = datetime.now(config.ZONA_HORARIA).strftime("%d/%m/%Y")

# Piezas de todo el equipo (imágenes y textos): salen de DynamoDB, sin Bedrock.
piezas = datos.listar_piezas()
imagenes = [p for p in piezas if p["tipo"] == "imagen"] if puede(rol, "ver_galeria") else []
# Lo que espera algo de este usuario, textos e imágenes juntos (I29): al
# aprobador, lo que está en revisión; a los autores, sus borradores y lo devuelto.
mias_pendientes = panel_revision.orden_pendientes(
    [p for p in piezas if (p["tipo"] == "texto" or puede(rol, "ver_galeria"))
     and revision.me_toca(p, usuario)])
pendientes = [p for p in piezas if p["estado"] == "en_revision"]

# --- Bloque principal: qué puede hacer hoy este rol ---------------------------------
with st.container(key="hero"):
    st.html(f'<p class="vs-seccion" style="color:#8FD3FF">{ROLES[rol]} · {fecha}</p>')
    if puede(rol, "generar_imagen"):
        st.markdown(f"# ¿Qué creamos hoy, {ui.escapar_md(nombre_pila)}?")
        st.markdown("Describe una pieza y en menos de un minuto tendrás la imagen en la galería, "
                    "lista para revisar.")
    elif puede(rol, "aprobar"):
        st.markdown(f"# Hola, {ui.escapar_md(nombre_pila)}")
        if mias_pendientes:
            st.markdown(f"Tienes {len(mias_pendientes)} "
                        f"{'pieza pendiente' if len(mias_pendientes) == 1 else 'piezas pendientes'} "
                        "de revisión. Las tienes en la lista de abajo.")
        else:
            st.markdown("No hay piezas pendientes de revisión. Cuando el equipo envíe una, "
                        "aparecerá aquí abajo.")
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


# --- Esperan algo de ti (bloque 3) ---------------------------------------------------


def abrir(pieza):
    """Callback de Abrir: deja dicho qué pieza abrir; el cambio de página se hace
    al empezar la siguiente ejecución (Streamlit no cambia de página en un callback)."""
    if pieza["tipo"] == "texto":
        st.session_state["texto_abierto"] = pieza["activo_id"]
        st.session_state["ir_a"] = "paginas/textos.py"
    else:
        st.session_state["abrir_imagen"] = pieza["activo_id"]
        st.session_state["ir_a"] = "paginas/galeria.py"


with st.container(key="tarjeta_bandeja_inicio"):
    st.markdown(f"**Esperan algo de ti** · {len(mias_pendientes)}")
    if not mias_pendientes:
        st.caption("Ahora mismo no tienes nada pendiente. Cuando una pieza te necesite, "
                   "aparecerá aquí.")
    for n, pieza in enumerate(mias_pendientes):
        if n:
            st.divider()
        panel_revision.fila_pieza(pieza, usuario, on_click=abrir, clave="i",
                                  mostrar_tipo=True)
st.space("small")

# --- Cifras del día ------------------------------------------------------------
# Salen de las tablas de activos y eventos; no llaman a Bedrock.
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
cifras.append(("Imágenes en la galería", len(imagenes), None))
cifras.append(("En revisión", len(pendientes), "Imágenes y textos esperando al aprobador."))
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
    "descargar": "Descargar piezas aprobadas para publicarlas",
    "editar_texto": "Editar textos con Claude",
    "comentar": "Comentar piezas",
    "enviar_a_revision": "Enviar piezas a revisión",
    "aprobar": "Aprobar piezas o pedir cambios",
    "ver_costes": "Ver el panel de costes",
    "gestionar_usuarios": "Gestionar usuarios",
}
disponibles = {"generar_imagen", "ver_galeria", "descargar", "ver_textos", "editar_texto",
               "comentar", "enviar_a_revision", "aprobar"}
with st.expander(f"Qué puedes hacer como {ROLES[rol]}", icon=":material/badge:"):
    lineas = []
    for accion, roles in MATRIZ.items():
        if rol in roles:
            extra = "" if accion in disponibles else " · *próximamente*"
            lineas.append(f":material/check: {nombres[accion]}{extra}")
    st.markdown("  \n".join(lineas))
    st.caption("Las imágenes y textos se generan con IA y necesitan revisión humana "
               "antes de publicarse.")

# --- Registro de actividad (R9) ---------------------------------------------------
# Lo ven los roles con acceso a costes: es el registro de auditoría del día.
if puede(rol, "ver_costes") and eventos_hoy:
    with st.expander(f"Registro de actividad de hoy ({len(eventos_hoy)} eventos)",
                     icon=":material/receipt_long:"):
        filas = [{
            "Hora": ui.fecha_local(e["fecha_id"].split("#")[0])[-5:],
            "Usuario": e["usuario"],
            "Evento": e["tipo"],
            "Pieza": e.get("activo_id", "")[:8],
            "Detalle": " · ".join(f"{k}={e[k]}" for k in ("accion", "desde", "hacia", "version",
                                                         "operacion", "coste_usd") if k in e),
        } for e in sorted(eventos_hoy, key=lambda e: e["fecha_id"], reverse=True)]
        st.dataframe(filas, hide_index=True, width="stretch")
        salida = io.StringIO()
        escritor = csv.DictWriter(salida, fieldnames=list(filas[0]))
        escritor.writeheader()
        escritor.writerows(filas)
        st.download_button("Descargar CSV", salida.getvalue(),
                           file_name=f"actividad_{datos.hoy()}.csv", mime="text/csv",
                           icon=":material/download:", on_click="ignore")
