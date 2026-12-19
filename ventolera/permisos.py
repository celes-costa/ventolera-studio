"""Roles y matriz de permisos (R8).

La matriz es la única fuente de verdad: las páginas la usan para decidir qué
se muestra, y las funciones que guardan datos la vuelven a comprobar antes de
escribir. Así un permiso no depende solo de que un botón esté oculto.
"""

ROLES = {
    "administrador": "Administrador",
    "disenador": "Diseñador",
    "redactor": "Redactor",
    "aprobador": "Aprobador",
}

# Acción -> roles que pueden hacerla. Algunas acciones se usarán en los
# bloques siguientes (textos, revisión, costes), pero las dejo definidas desde
# el principio para que la matriz se pruebe entera.
MATRIZ = {
    "generar_imagen": {"administrador", "disenador"},
    "ver_galeria": {"administrador", "disenador", "redactor", "aprobador"},
    "descargar": {"administrador", "disenador", "redactor", "aprobador"},
    "ver_textos": {"administrador", "disenador", "redactor", "aprobador"},
    "editar_texto": {"administrador", "redactor"},
    "comentar": {"administrador", "disenador", "redactor", "aprobador"},
    "enviar_a_revision": {"administrador", "disenador", "redactor"},
    "aprobar": {"aprobador"},
    "ver_costes": {"administrador", "aprobador"},
    "gestionar_usuarios": {"administrador"},
}


class PermisoDenegado(Exception):
    """El usuario no tiene permiso para la acción que intenta hacer."""


def puede(rol, accion):
    if accion not in MATRIZ:
        raise KeyError(f"Acción desconocida: {accion}")
    return rol in MATRIZ[accion]


def exigir(usuario, accion):
    """Lanza PermisoDenegado si el usuario no puede hacer la acción."""
    if not usuario or not puede(usuario["rol"], accion):
        rol = usuario["rol"] if usuario else "anónimo"
        raise PermisoDenegado(f"El rol {rol} no puede hacer: {accion}")
