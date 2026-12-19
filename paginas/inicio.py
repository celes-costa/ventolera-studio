"""Página de inicio: saludo, piezas pendientes de revisión, cifras del día y últimas piezas."""

import csv
import io
from datetime import datetime

import streamlit as st

from ventolera import auth, config, costes, datos, panel_revision, ui
from ventolera.permisos import MATRIZ, ROLES, puede

usuario = auth.usuario_actual()
rol = usuario["rol"]

nombre_pila = usuario["nombre"].split(" (")[0]
fecha = datetime.now(config.ZONA_HORARIA).strftime("%d/%m/%Y")

# Piezas de todo el equipo (imágenes y textos): salen de DynamoDB, sin Bedrock.
piezas = datos.listar_piezas()
imagenes = [p for p in piezas if p["tipo"] == "imagen"] if puede(rol, "ver_galeria") else []
# El aprobador ve lo que espera su decisión, la más antigua primero.
pendientes = sorted((p for p in piezas if p["estado"] == "en_revision"),
                    key=lambda p: p.get("enviado", p["fecha"]))
# Los autores ven sus piezas devueltas con cambios pedidos.
devueltas = [p for p in piezas if p["estado"] == "rechazado" and p["autor"] == usuario["usuario"]]

# --- Bloque principal: qué puede hacer hoy este rol ---------------------------------
with st.container(key="hero"):
    st.html(f'<p class="vs-seccion" style="color:#8FD3FF">{ROLES[rol]} · {fecha}</p>')
    if puede(rol, "generar_imagen"):
        st.markdown(f"# ¿Qué creamos hoy, {ui.escapar_md(nombre_pila)}?")
        st.markdown("Describe una pieza y en menos de un minuto tendrás la imagen en la galería, "
                    "lista para revisar.")
    elif puede(rol, "aprobar"):
        st.markdown(f"# Hola, {ui.escapar_md(nombre_pila)}")
        if pendientes:
            st.markdown(f"Tienes {len(pendientes)} "
                        f"{'pieza pendiente' if len(pendientes) == 1 else 'piezas pendientes'} "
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


# --- Pendientes de revisión y cambios pedidos (bloque 3) ---------------------------


def abrir(pieza):
    """Abre la pieza en su página: el texto en Textos, la imagen en su ficha."""
    if pieza["tipo"] == "texto":
        st.session_state["texto_abierto"] = pieza["activo_id"]
        st.switch_page("paginas/textos.py")
    st.session_state["abrir_imagen"] = pieza["activo_id"]
    st.switch_page("paginas/galeria.py")


def lista_piezas(titulo, lista, explicacion, clave):
    with st.container(key=f"tarjeta_{clave}"):
        st.markdown(f"**{titulo}** · {len(lista)}")
        st.caption(explicacion)
        for pieza in lista:
            icono = ":material/edit_note:" if pieza["tipo"] == "texto" else ":material/image:"
            with st.container(horizontal=True, vertical_alignment="center", gap="small"):
                detalle = [ui.escapar_md(pieza["autor_nombre"]),
                           ui.fecha_local(pieza.get("estado_fecha") or pieza["fecha"]),
                           panel_revision.contador(pieza)]
                st.markdown(f"{icono} **{ui.escapar_md(datos.titulo_corto(pieza['titulo'], 48))}**"
                            f"  \n:gray[{' · '.join(d for d in detalle if d)}]")
                st.space("stretch")
                if st.button("Abrir", icon=":material/arrow_forward:", type="tertiary",
                             key=f"{clave}_{pieza['activo_id']}"):
                    abrir(pieza)


columnas_listas = []
if puede(rol, "aprobar"):
    columnas_listas.append(("Pendientes de revisión", pendientes,
                            "Primero la que más tiempo lleva esperando.", "pendientes"))
if devueltas:
    columnas_listas.append(("Te han pedido cambios", devueltas,
                            "Lee los comentarios, haz los cambios y vuelve a enviarla.",
                            "devueltas"))
if columnas_listas:
    for columna, argumentos in zip(st.columns(len(columnas_listas)), columnas_listas):
        with columna:
            lista_piezas(*argumentos)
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
