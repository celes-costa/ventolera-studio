"""Prueba cada celda de la matriz de permisos (R8)."""

import pytest

from ventolera.permisos import MATRIZ, ROLES, PermisoDenegado, exigir, puede

# Lo que esperamos, escrito a mano y por separado de la matriz del código:
# si alguien cambia un permiso sin querer, esta prueba falla.
ESPERADO = {
    "generar_imagen": {"administrador", "disenador"},
    "ver_galeria": set(ROLES),
    "descargar": set(ROLES),
    "ver_textos": set(ROLES),
    "editar_texto": {"administrador", "redactor"},
    "comentar": set(ROLES),
    "enviar_a_revision": {"administrador", "disenador", "redactor"},
    "aprobar": {"aprobador"},
    "ver_costes": {"administrador", "aprobador"},
    "gestionar_usuarios": {"administrador"},
}


def test_la_matriz_tiene_todas_las_acciones():
    assert set(MATRIZ) == set(ESPERADO)


@pytest.mark.parametrize("accion", ESPERADO)
@pytest.mark.parametrize("rol", ROLES)
def test_celda(rol, accion):
    assert puede(rol, accion) == (rol in ESPERADO[accion])


def test_solo_el_aprobador_aprueba():
    assert [r for r in ROLES if puede(r, "aprobar")] == ["aprobador"]


def test_exigir_bloquea_y_deja_pasar():
    exigir({"usuario": "lucia", "rol": "disenador"}, "generar_imagen")
    with pytest.raises(PermisoDenegado):
        exigir({"usuario": "pablo", "rol": "redactor"}, "generar_imagen")
    with pytest.raises(PermisoDenegado):
        exigir(None, "ver_galeria")


def test_accion_desconocida():
    with pytest.raises(KeyError):
        puede("administrador", "borrar_todo")
