"""API para el frontal en React: login con token y permisos (R8, R10).

No llama a AWS: sustituyo la búsqueda del usuario y el registro de eventos
por funciones de prueba, porque lo que se prueba aquí es la capa HTTP.
"""

import pytest
from fastapi.testclient import TestClient

from api import main, tokens

REDACTORA = {"usuario": "redactor", "nombre": "Lucía", "rol": "redactor"}


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setenv("VENTOLERA_JWT_SECRETO", "x" * 64)
    eventos = []
    monkeypatch.setattr(main.datos, "registrar_evento", lambda u, t, **d: eventos.append((u, t)))
    monkeypatch.setattr(
        main.acceso,
        "autenticar",
        lambda u, c: dict(REDACTORA) if (u, c) == ("redactor", "buena") else None,
    )
    c = TestClient(main.app)
    c.eventos = eventos
    return c


def test_salud(cliente):
    assert cliente.get("/api/salud").json() == {"estado": "ok"}


def test_login_correcto_da_un_token_que_sirve(cliente):
    r = cliente.post("/api/login", json={"usuario": " Redactor ", "contrasena": "buena"})
    assert r.status_code == 200
    token = r.json()["token"]
    yo = cliente.get("/api/yo", headers={"Authorization": f"Bearer {token}"})
    assert yo.json()["usuario"] == REDACTORA
    assert cliente.eventos == [("redactor", "login_ok")]


def test_login_fallido_no_dice_que_fallo(cliente):
    r = cliente.post("/api/login", json={"usuario": "redactor", "contrasena": "mala"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Usuario o contraseña incorrectos."
    assert "token" not in r.json()
    assert cliente.eventos == [("redactor", "login_fallido")]


@pytest.mark.parametrize("cabecera", [None, "Bearer", "Basic abc", "Bearer no-es-un-token"])
def test_sin_token_valido_no_entra(cliente, cabecera):
    headers = {"Authorization": cabecera} if cabecera else {}
    assert cliente.get("/api/yo", headers=headers).status_code == 401


def test_token_caducado_o_de_otra_clave(cliente, monkeypatch):
    monkeypatch.setattr(tokens, "DURACION", tokens.timedelta(seconds=-1))
    caducado = tokens.crear(REDACTORA)
    with pytest.raises(tokens.TokenInvalido):
        tokens.leer(caducado)
    monkeypatch.setattr(tokens, "DURACION", tokens.timedelta(hours=8))
    ajeno = tokens.jwt.encode({"sub": "admin", "nombre": "x", "rol": "administrador",
                               "exp": 9999999999}, "otra-clave" * 8, algorithm="HS256")
    assert cliente.get("/api/yo", headers={"Authorization": f"Bearer {ajeno}"}).status_code == 401


def test_sin_secreto_no_firma(monkeypatch):
    monkeypatch.setenv("VENTOLERA_JWT_SECRETO", "corta")
    with pytest.raises(RuntimeError):
        tokens.crear(REDACTORA)


def test_permiso_denegado_es_403():
    from ventolera.permisos import PermisoDenegado

    respuesta = main._permiso_denegado(None, PermisoDenegado("no"))
    assert respuesta.status_code == 403
