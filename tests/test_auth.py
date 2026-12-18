"""Contraseñas con bcrypt (R8, R10)."""

import pytest

from ventolera.contrasenas import comprobar_contrasena, hash_contrasena


def test_hash_y_comprobacion():
    h = hash_contrasena("una-contraseña-larga")
    assert h.startswith("$2b$") and "una-contraseña" not in h
    assert comprobar_contrasena("una-contraseña-larga", h)
    assert not comprobar_contrasena("otra", h)


def test_dos_hashes_de_la_misma_contraseña_son_distintos():
    assert hash_contrasena("igual-igual") != hash_contrasena("igual-igual")


def test_mas_de_72_bytes():
    with pytest.raises(ValueError):
        hash_contrasena("a" * 73)
    assert not comprobar_contrasena("a" * 73, hash_contrasena("a" * 72))
