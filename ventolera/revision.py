"""Flujo de revisión y aprobación de piezas (R9, R11).

Aquí solo están las reglas, sin AWS ni Streamlit, para poder probarlas con
pytest. datos.py las aplica antes de escribir y las páginas las usan para
decidir qué botones enseñar.

Estados de una pieza:

    borrador --enviar--> en_revision --aprobar--> aprobado
        ^                  |    |
        +----retirar-------+    +--pedir_cambios--> rechazado ("Cambios pedidos")

Editar un texto aprobado o con cambios pedidos crea una versión nueva y lo
devuelve a borrador. Mientras está en revisión no se puede editar.
"""

from ventolera.permisos import PermisoDenegado, puede

MAX_COMENTARIO = 1000
MAX_BRIEFING = 600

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
}

# Frases para el registro de actividad de cada pieza.
FRASES = {
    "enviar": "envió {v} a revisión",
    "retirar": "retiró {v} de revisión",
    "aprobar": "aprobó {v}",
    "pedir_cambios": "pidió cambios en {v}",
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
        raise ErrorRevision("Añade la nota de briefing antes de enviar la pieza a revisión: "
                            "el aprobador la usa para juzgarla.")
    if accion == "pedir_cambios" and not comentario.strip():
        raise ErrorRevision("Para pedir cambios hay que explicar qué cambiar en un comentario.")
    if len(comentario) > MAX_COMENTARIO:
        raise ErrorRevision(f"El comentario no puede pasar de {MAX_COMENTARIO} caracteres.")


def acciones_posibles(pieza, usuario):
    """Acciones que este usuario puede hacer ahora mismo sobre la pieza.

    No exige comentario ni briefing: esas condiciones se explican en pantalla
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
