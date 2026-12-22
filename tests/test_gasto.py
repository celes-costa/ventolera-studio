"""Panel de costes (R13): resumen del mes a partir de los eventos."""

import pytest

from ventolera import costes, datos, gasto

DIAS = ["2026-12-01", "2026-12-02"]


def _evento(dia, usuario, tipo, **extra):
    return {"dia": dia, "fecha_id": f"{dia}T10:00:00#a", "usuario": usuario, "tipo": tipo, **extra}


EVENTOS = [
    _evento(DIAS[0], "disenador", "imagen_generada", coste_usd=0.07, coste_moderacion_usd=0.001),
    _evento(DIAS[0], "disenador", "contenido_bloqueado", donde="descripcion",
            coste_moderacion_usd=0.0003),
    _evento(DIAS[1], "disenador", "contenido_bloqueado", donde="imagen", coste_usd=0.07),
    _evento(DIAS[1], "redactor", "edicion_propuesta", operacion="corregir", coste_usd=0.002),
    _evento(DIAS[1], "redactor", "edicion_propuesta", operacion="resumir", coste_usd=0.001),
    _evento(DIAS[1], "redactor", "imagen_generada", modelo=costes.MODELO_SIMULADO, coste_usd=0),
    _evento(DIAS[1], "redactor", "login_ok"),
]


def test_el_total_cuadra_con_cada_desglose_y_con_el_gasto_de_inicio():
    r = gasto.resumir(EVENTOS, DIAS)
    assert r["total_usd"] == pytest.approx(0.1443)
    assert r["total_usd"] == pytest.approx(datos.gasto_del_dia(EVENTOS))
    for desglose in ("por_dia", "por_persona", "por_operacion"):
        assert sum(f["coste_usd"] for f in r[desglose]) == pytest.approx(r["total_usd"])


def test_medios_solo_del_modelo_y_sin_lo_simulado():
    r = gasto.resumir(EVENTOS, DIAS)
    assert r["medio_imagen_usd"] == pytest.approx(0.07)
    assert r["medio_edicion_usd"] == pytest.approx(0.0015)
    redactor = next(p for p in r["por_persona"] if p["usuario"] == "redactor")
    assert (redactor["imagenes"], redactor["ediciones"]) == (0, 2)


def test_mes_sin_gasto():
    r = gasto.resumir([], DIAS)
    assert r["total_usd"] == 0 and r["medio_imagen_usd"] is None
    assert [d["coste_usd"] for d in r["por_dia"]] == [0, 0]


def test_dias_del_mes():
    assert gasto.dias_del_mes("2026-12", "2026-12-03") == ["2026-12-01", "2026-12-02", "2026-12-03"]
    assert len(gasto.dias_del_mes("2026-11", "2026-12-03")) == 30
    for malo in ("2027-01", "2026-13", "diciembre", ""):
        with pytest.raises(ValueError):
            gasto.dias_del_mes(malo, "2026-12-03")
