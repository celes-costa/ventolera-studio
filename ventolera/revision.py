"""Flujo de revisión y aprobación de piezas (R9, R11).

Aquí solo están las reglas, sin AWS ni Streamlit, para poder probarlas con
pytest. datos.py las aplica antes de escribir y las páginas las usan para
decidir qué botones enseñar.

Estados de una pieza:

    borrador --enviar--> en_revision --aprobar--> aprobado
        ^                  |    |
        +----retirar-------+    +--pedir_cambios--> rechazado ("Cambios pedidos")

    aprobado --deshacer_aprobacion--> en_revision (I49, D35)

Editar un texto aprobado o con cambios pedidos crea una versión nueva y lo
devuelve a borrador. Mientras está en revisión no se puede editar.
"""

from ventolera.permisos import PermisoDenegado, puede

MAX_COMENTARIO = 1000
MAX_BRIEFING = 600

# En pantalla se habla de "encargo del cliente" y no de "briefing" (I27): es la
# palabra de agencia, pero se entiende mejor en castellano. En el código y en la
# base de datos el campo sigue llamándose briefing.
AYUDA_ENCARGO = ("Lo que pide el cliente: objetivo, público, tono y lo que hay que evitar. "
                 "En las agencias se llama briefing.")

ACCIONES = {
    "enviar": {
        "nombre": "Enviar a revisión",
        "desde": "borrador",
        "hacia": "en_revision",
        "permiso": "enviar_a_revision",
        "solo_autor": True,
    },
    "retirar": {
        "nombre": "Retirar de revisión",
        "desde": "en_revision",
        "hacia": "borrador",
        "permiso": "enviar_a_revision",
        "solo_autor": True,
    },
    "aprobar": {
        "nombre": "Aprobar",
        "desde": "en_revision",
        "hacia": "aprobado",
        "permiso": "aprobar",
        "solo_autor": False,
    },
    "pedir_cambios": {
        "nombre": "Pedir cambios",
        "desde": "en_revision",
        "hacia": "rechazado",
        "permiso": "aprobar",
        "solo_autor": False,
    },
    # Una aprobación por error no tenía vuelta atrás (I49): la pieza vuelve a
    # revisión y el aprobador decide otra vez.
    "deshacer_aprobacion": {
        "nombre": "Deshacer la aprobación",
        "desde": "aprobado",
        "hacia": "en_revision",
        "permiso": "aprobar",
        "solo_autor": False,
    },
}

# Frases para el registro de actividad de cada pieza.
FRASES = {
    "enviar": "envió {v} a revisión",
    "retirar": "retiró {v} de revisión",
    "aprobar": "aprobó {v}",
    "pedir_cambios": "pidió cambios en {v}",
    "deshacer_aprobacion": "deshizo la aprobación de {v}",
    "descargar": "descargó {v} para publicar",
    "vuelve_a_borrador": "guardó {v}: la pieza vuelve a borrador",
}


class ErrorRevision(Exception):
    """La acción no se puede hacer con la pieza en su estado actual."""


def es_autor_o_admin(pieza, usuario):
    return usuario["usuario"] == pieza["autor"] or usuario["rol"] == "administrador"


def comprobar(pieza, usuario, accion, comentario=""):
    """Lanza PermisoDenegado o ErrorRevision si la acción no está permitida."""
    regla = ACCIONES.get(accion)
    if regla is None:
        raise ErrorRevision(f"Acción desconocida: {accion}")
    if not puede(usuario["rol"], regla["permiso"]):
        raise PermisoDenegado(f"El rol {usuario['rol']} no puede: {regla['nombre'].lower()}")
    if regla["solo_autor"] and not es_autor_o_admin(pieza, usuario):
        raise PermisoDenegado("Solo el autor de la pieza o el administrador pueden hacerlo.")
    if pieza["estado"] != regla["desde"]:
        raise ErrorRevision(f"No se puede {regla['nombre'].lower()} una pieza en estado "
                            f"{pieza['estado']}.")
    if accion == "enviar" and not (pieza.get("briefing") or "").strip():
        raise ErrorRevision("Escribe qué pidió el cliente antes de enviar la pieza a "
                            "revisión: el aprobador lo usa para juzgarla.")
    if accion == "enviar" and not (pieza.get("cliente") or "").strip():
        raise ErrorRevision("Indica el cliente antes de enviar la pieza a revisión.")
    if accion == "pedir_cambios" and not comentario.strip():
        raise ErrorRevision("Para pedir cambios hay que explicar qué cambiar en un comentario.")
    if len(comentario) > MAX_COMENTARIO:
        raise ErrorRevision(f"El comentario no puede pasar de {MAX_COMENTARIO} caracteres.")


# Borrar (I35): solo lo que nadie ha revisado todavía o lo devuelto con cambios.
# Lo que está en revisión o aprobado no se borra, para no perder la traza de
# quién aprobó qué. El registro de eventos (y el gasto) se conserva siempre.
ESTADOS_BORRABLES = ("borrador", "rechazado")


def puede_borrar(pieza, usuario):
    return pieza["estado"] in ESTADOS_BORRABLES and es_autor_o_admin(pieza, usuario)


# El encargo y el cliente son lo que usa el aprobador para juzgar la pieza: solo
# se cambian antes de enviarla o cuando vuelve con cambios pedidos (I46).
ESTADOS_ENCARGO_EDITABLE = ("borrador", "rechazado")


def puede_editar_encargo(pieza, usuario):
    return pieza["estado"] in ESTADOS_ENCARGO_EDITABLE and es_autor_o_admin(pieza, usuario)


def comprobar_borrar(pieza, usuario):
    if not es_autor_o_admin(pieza, usuario):
        raise PermisoDenegado("Solo el autor de la pieza o el administrador pueden borrarla.")
    if pieza["estado"] not in ESTADOS_BORRABLES:
        raise ErrorRevision("Solo se pueden borrar piezas en borrador o con cambios pedidos.")


def acciones_posibles(pieza, usuario):
    """Acciones que este usuario puede hacer ahora mismo sobre la pieza.

    No exige comentario ni encargo: esas condiciones se explican en pantalla
    en vez de esconder el botón.
    """
    posibles = []
    for accion, regla in ACCIONES.items():
        if pieza["estado"] != regla["desde"] or not puede(usuario["rol"], regla["permiso"]):
            continue
        if regla["solo_autor"] and not es_autor_o_admin(pieza, usuario):
            continue
        posibles.append(accion)
    return posibles


def falta_para_enviar(pieza):
    """Lo que falta para poder enviar la pieza, en palabras, o cadena vacía."""
    faltan = [nombre for campo, nombre in (("cliente", "el cliente"),
                                           ("briefing", "el encargo"))
              if not (pieza.get(campo) or "").strip()]
    return " y ".join(faltan)


def sustituida(pieza):
    """Imagen con cambios pedidos cuyo autor ya ha enviado otra en su lugar (I49)."""
    return pieza["estado"] == "rechazado" and bool(pieza.get("sustituida_por"))


def puede_sustituir(pieza, usuario):
    """¿Puede este usuario enviar otra imagen en lugar de esta?"""
    return (pieza["tipo"] == "imagen" and pieza["estado"] == "rechazado"
            and es_autor_o_admin(pieza, usuario))


def me_toca(pieza, usuario):
    """¿Espera la pieza algo de este usuario? (filtro "Me toca" y punto naranja).

    Al aprobador le toca lo que está en revisión. Al autor, sus borradores y
    las piezas en las que le han pedido cambios, salvo que ya haya enviado otra
    imagen en su lugar (I49).
    """
    if sustituida(pieza):
        return False
    if pieza["estado"] == "en_revision":
        return puede(usuario["rol"], "aprobar")
    return (pieza["estado"] in ("borrador", "rechazado")
            and pieza["autor"] == usuario["usuario"])


def turno(pieza, usuario):
    """Frase corta de a quién le toca, para la cabecera de la pieza.

    Devuelve (le_toca_a_este_usuario, frase).
    """
    estado = pieza["estado"]
    autor = pieza.get("autor_nombre") or "el autor"
    if me_toca(pieza, usuario):
        return True, {"en_revision": "Te toca decidir",
                      "rechazado": "Te toca hacer los cambios pedidos",
                      "borrador": "Te toca terminarla y enviarla a revisión"}[estado]
    if estado == "en_revision":
        return False, "Esperando la decisión del aprobador"
    if estado == "aprobado":
        return False, "Aprobada: lista para publicar"
    if sustituida(pieza):
        return False, "Sustituida por otra imagen"
    return False, f"Esperando a {autor}"


def a_quien_le_toca(pieza):
    """Frase corta para listas: quién tiene que mover la pieza ahora."""
    estado = pieza["estado"]
    if estado == "en_revision":
        return "Le toca al aprobador"
    if estado == "aprobado":
        return "Lista para publicar"
    if sustituida(pieza):
        return "Sustituida por otra imagen"
    return f"Le toca a {pieza.get('autor_nombre') or 'su autor'}"


def estado_tras_editar(estado):
    """Estado de un texto después de guardar una versión nueva."""
    if estado == "en_revision":
        raise ErrorRevision("El texto está en revisión. Retíralo de revisión para editarlo.")
    return "borrador"


def puede_resolver(comentario, pieza, usuario):
    """Marca un comentario como resuelto quien lo escribió, el autor o el admin."""
    return usuario["usuario"] == comentario["autor"] or es_autor_o_admin(pieza, usuario)


def puede_descargar_para_publicar(pieza, usuario):
    """R11: solo se descarga para publicar lo que una persona ha aprobado."""
    return pieza["estado"] == "aprobado" and puede(usuario["rol"], "descargar")


def nombre_version(version):
    return f"la v{version}" if version else "la imagen"


def frase(accion, version=None):
    return FRASES[accion].format(v=nombre_version(version))
