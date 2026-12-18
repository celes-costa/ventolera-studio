"""Pruebas del bloque de imágenes que no llaman a AWS (R1, R2, R15)."""

import base64
import io

import pytest
from PIL import Image

from ventolera import estilos, imagenes


def test_peticion_con_estilo_y_negativo():
    cuerpo = imagenes.construir_peticion(
        "una lata de horchata", "oleo", "4:5", 42, "texto, logotipos")
    assert cuerpo["prompt"].startswith("una lata de horchata, oil painting")
    assert cuerpo["aspect_ratio"] == "4:5"
    assert cuerpo["seed"] == 42
    assert cuerpo["output_format"] == "png"
    # El negativo del usuario va primero y luego el del estilo
    assert cuerpo["negative_prompt"].startswith("texto, logotipos, photograph")


def test_sin_estilo_no_cambia_la_descripcion():
    cuerpo = imagenes.construir_peticion("  un faro al atardecer ", "ninguno", "1:1", 0)
    assert cuerpo["prompt"] == "un faro al atardecer"
    assert "negative_prompt" not in cuerpo


def test_mismo_prompt_y_semilla_con_tres_estilos_da_prompts_distintos():
    prompts = {imagenes.construir_peticion("un faro", e, "1:1", 7)["prompt"]
               for e in ("anime", "oleo", "realismo")}
    assert len(prompts) == 3


def test_negativo_sin_repetidos():
    assert estilos.negativo_final("Photograph, texto", "anime") == \
        "Photograph, texto, photorealistic, 3d render"


def test_hay_al_menos_seis_estilos_incluidos_los_del_enunciado():
    reales = [e for e in estilos.ESTILOS if e != "ninguno"]
    assert len(reales) >= 6
    assert {"anime", "oleo", "realismo"} <= set(reales)


@pytest.mark.parametrize("descripcion, aspecto, semilla", [
    ("", "1:1", 0),
    ("x" * (imagenes.MAX_CARACTERES + 1), "1:1", 0),
    ("un faro", "7:3", 0),
    ("un faro", "1:1", -1),
    ("un faro", "1:1", imagenes.SEMILLA_MAX + 1),
])
def test_datos_no_validos(descripcion, aspecto, semilla):
    with pytest.raises(ValueError):
        imagenes.construir_peticion(descripcion, "anime", aspecto, semilla)


def test_respuesta_correcta():
    png = b"\x89PNG..."
    datos = {"seeds": [123], "finish_reasons": [None],
             "images": [base64.b64encode(png).decode()]}
    assert imagenes.leer_respuesta(datos) == (png, 123)


@pytest.mark.parametrize("motivo", ["Filter reason: prompt", "Filter reason: output image"])
def test_respuesta_filtrada(motivo):
    with pytest.raises(imagenes.ImagenFiltrada):
        imagenes.leer_respuesta({"finish_reasons": [motivo]})


def test_error_de_inferencia():
    with pytest.raises(imagenes.ErrorGeneracion):
        imagenes.leer_respuesta({"finish_reasons": ["Inference error"]})


def test_marca_de_ia_en_los_metadatos():
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8)).save(buffer, format="PNG")
    marcado = imagenes.marcar_como_ia(buffer.getvalue(), "Stable Image Core")
    assert "Generado con IA" in Image.open(io.BytesIO(marcado)).text["Comment"]
