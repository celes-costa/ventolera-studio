"""Reglas del flujo de revisión (R9, R11): quién puede mover cada pieza y cuándo."""

import pytest

from ventolera import revision
from ventolera.permisos import PermisoDenegado

USUARIOS = {
    "admin": {"usuario": "admin", "nombre": "Admin", "rol": "administrador"},
    "disenador": {"usuario": "disenador", "nombre": "Lucía", "rol": "disenador"},
    "redactor": {"usuario": "redactor", "nombre": "Pablo", "rol": "redactor"},
    "otro_redactor": {"usuario": "otro", "nombre": "Otro", "rol": "redactor"},
    "aprobador": {"usuario": "aprobador", "nombre": "Marta", "rol": "aprobador"},
}


def pieza(estado="borrador", autor="redactor", briefing="Post de verano, tono cercano"):
    return {"activo_id": "a1", "autor": autor, "estado": estado, "briefing": briefing}


def test_el_autor_envia_a_revision():
    revision.comprobar(pieza(), USUARIOS["redactor"], "enviar")


def test_sin_briefing_no_se_envia():
    with pytest.raises(revision.ErrorRevision, match="briefing"):
        revision.comprobar(pieza(briefing="  "), USUARIOS["redactor"], "enviar")


def test_otro_redactor_no_envia_una_pieza_ajena():
    with pytest.raises(PermisoDenegado):
        revision.comprobar(pieza(), USUARIOS["otro_redactor"], "enviar")


def test_el_admin_puede_enviar_una_pieza_ajena():
    revision.comprobar(pieza(), USUARIOS["admin"], "enviar")


@pytest.mark.parametrize("quien", ["admin", "disenador", "redactor"])
def test_solo_el_aprobador_aprueba(quien):
    with pytest.raises(PermisoDenegado):
        revision.comprobar(pieza("en_revision", autor=USUARIOS[quien]["usuario"]),
                           USUARIOS[quien], "aprobar")


def test_el_aprobador_aprueba_sin_comentario():
    revision.comprobar(pieza("en_revision"), USUARIOS["aprobador"], "aprobar")


def test_pedir_cambios_exige_comentario():
    with pytest.raises(revision.ErrorRevision, match="comentario"):
        revision.comprobar(pieza("en_revision"), USUARIOS["aprobador"], "pedir_cambios", "  ")
    revision.comprobar(pieza("en_revision"), USUARIOS["aprobador"], "pedir_cambios",
                       "Falta el precio en la segunda frase")


@pytest.mark.parametrize("estado", ["borrador", "aprobado", "rechazado"])
def test_solo_se_decide_lo_que_esta_en_revision(estado):
    with pytest.raises(revision.ErrorRevision):
        revision.comprobar(pieza(estado), USUARIOS["aprobador"], "aprobar")


def test_acciones_posibles_por_rol_y_estado():
    assert revision.acciones_posibles(pieza(), USUARIOS["redactor"]) == ["enviar"]
    assert revision.acciones_posibles(pieza(), USUARIOS["aprobador"]) == []
    assert revision.acciones_posibles(pieza("en_revision"), USUARIOS["redactor"]) == ["retirar"]
    assert revision.acciones_posibles(pieza("en_revision"), USUARIOS["aprobador"]) == [
        "aprobar", "pedir_cambios"]
    assert revision.acciones_posibles(pieza("aprobado"), USUARIOS["aprobador"]) == []


def test_editar_vuelve_a_borrador_y_en_revision_no_se_edita():
    assert revision.estado_tras_editar("aprobado") == "borrador"
    assert revision.estado_tras_editar("rechazado") == "borrador"
    with pytest.raises(revision.ErrorRevision):
        revision.estado_tras_editar("en_revision")


@pytest.mark.parametrize("estado", ["borrador", "en_revision", "rechazado"])
def test_solo_se_descarga_para_publicar_lo_aprobado(estado):
    assert not revision.puede_descargar_para_publicar(pieza(estado), USUARIOS["redactor"])
    assert revision.puede_descargar_para_publicar(pieza("aprobado"), USUARIOS["redactor"])


def test_quien_resuelve_un_comentario():
    comentario = {"autor": "aprobador"}
    assert revision.puede_resolver(comentario, pieza(), USUARIOS["aprobador"])
    assert revision.puede_resolver(comentario, pieza(), USUARIOS["redactor"])   # autor
    assert not revision.puede_resolver(comentario, pieza(), USUARIOS["disenador"])
