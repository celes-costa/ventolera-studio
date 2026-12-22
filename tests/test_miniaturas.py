"""Miniaturas y enlaces que se reutilizan (I50). No tocan AWS."""

import io

from PIL import Image

from ventolera import datos, imagenes


def _png(ancho, alto):
    salida = io.BytesIO()
    Image.effect_noise((ancho, alto), 60).convert("RGB").save(salida, format="PNG")
    return salida.getvalue()


def test_miniatura_mas_pequena_y_con_la_misma_proporcion():
    png = _png(1344, 768)
    mini = imagenes.miniatura(png)
    with Image.open(io.BytesIO(mini)) as imagen:
        assert imagen.format == "WEBP"
        assert imagen.width == imagenes.LADO_MINIATURA
        assert abs(imagen.width / imagen.height - 1344 / 768) < 0.01
    assert len(mini) < len(png) / 4


def test_el_enlace_se_reutiliza_y_se_renueva_antes_de_caducar(monkeypatch):
    firmas, reloj = [], [1000.0]

    def firmar(clave, **_):
        firmas.append(clave)
        return f"https://s3/{clave}?{len(firmas)}"

    monkeypatch.setattr(datos, "_enlaces", {})
    monkeypatch.setattr(datos, "url_firmada", firmar)
    monkeypatch.setattr(datos.time, "monotonic", lambda: reloj[0])
    primero = datos.url_para_ver("a.png")
    reloj[0] += 9 * 60
    assert datos.url_para_ver("a.png") == primero
    reloj[0] += 2 * 60
    assert datos.url_para_ver("a.png") != primero
    assert datos._SEGUNDOS_REUTILIZAR < datos.config.CADUCIDAD_URL_SEGUNDOS


def test_si_falla_la_miniatura_la_imagen_se_guarda_igual():
    assert datos._subir_miniatura("a.png", b"esto no es un PNG") is None
