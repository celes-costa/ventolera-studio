"""Pruebas del bloque de imágenes que no llaman a AWS (R1, R2, R15)."""

import base64
import io

import pytest
from PIL import Image

from ventolera import costes, estilos, imagenes

ESTRUCTURA = "us.stability.stable-image-control-structure-v1:0"
GUIA = "us.stability.stable-image-style-guide-v1:0"


def _png(ancho, alto, formato="PNG"):
    buffer = io.BytesIO()
    Image.new("RGB", (ancho, alto), (200, 120, 40)).save(buffer, format=formato)
    return buffer.getvalue()


def _tamano(b64):
    return Image.open(io.BytesIO(base64.b64decode(b64))).size


def test_peticion_con_estilo_y_negativo():
    cuerpo = imagenes.construir_peticion(
        "una lata de horchata", "oleo", "4:5", 42, "texto, logotipos")
    assert cuerpo["prompt"].startswith("una lata de horchata, oil painting")
    assert cuerpo["seed"] == 42
    assert cuerpo["output_format"] == "png"
    # El negativo del usuario va primero, luego el del estilo y al final el fijo
    assert cuerpo["negative_prompt"].startswith("texto, logotipos, photograph")
    assert cuerpo["negative_prompt"].endswith(estilos.NEGATIVO_BASE)


def test_por_defecto_control_structure_con_lienzo_del_formato():
    cuerpo = imagenes.construir_peticion("un faro", "realismo", "16:9", 0)
    assert costes.MODELO_IMAGEN_DEFECTO == ESTRUCTURA
    assert cuerpo["control_strength"] == imagenes.INFLUENCIA_LIENZO
    assert "aspect_ratio" not in cuerpo  # el formato lo da el tamaño del lienzo
    assert _tamano(cuerpo["image"]) == imagenes.LIENZOS["16:9"]


def test_todos_los_lienzos_cumplen_los_limites_de_la_api():
    for aspecto, (ancho, alto) in imagenes.LIENZOS.items():
        assert aspecto in imagenes.ASPECTOS
        assert min(ancho, alto) >= 64 and ancho * alto <= 9_437_184
        assert 1 / 2.5 <= ancho / alto <= 2.5


def test_style_guide_necesita_referencia():
    with pytest.raises(ValueError):
        imagenes.construir_peticion("un faro", "realismo", "1:1", 0, modelo=GUIA)


def test_style_guide_con_referencia():
    referencia = imagenes.preparar_referencia(_png(300, 200, "JPEG"))
    cuerpo = imagenes.construir_peticion("un faro", "acuarela", "9:16", 5, modelo=GUIA,
                                         referencia=referencia, fidelidad=0.3)
    assert cuerpo["image"] == referencia
    assert cuerpo["aspect_ratio"] == "9:16"
    assert cuerpo["fidelity"] == 0.3
    assert "control_strength" not in cuerpo


def test_referencia_grande_se_reduce():
    ancho, alto = _tamano(imagenes.preparar_referencia(_png(2400, 1600)))
    assert ancho * alto <= imagenes.MAX_PIXELES_REFERENCIA
    assert abs(ancho / alto - 1.5) < 0.01


@pytest.mark.parametrize("datos", [b"no es una imagen", _png(50, 50), _png(800, 200)])
def test_referencia_no_valida(datos):
    with pytest.raises(ValueError):
        imagenes.preparar_referencia(datos)


def test_modelo_legacy_da_mensaje_claro():
    from botocore.exceptions import ClientError
    error = ClientError({"Error": {"Code": "ResourceNotFoundException"}}, "InvokeModel")
    assert "ya no está disponible" in imagenes.mensaje_error(error)


def test_sin_estilo_no_cambia_la_descripcion():
    cuerpo = imagenes.construir_peticion("  un faro al atardecer ", "ninguno", "1:1", 0)
    assert cuerpo["prompt"] == "un faro al atardecer"
    assert cuerpo["negative_prompt"] == estilos.NEGATIVO_BASE


def test_mismo_prompt_y_semilla_con_tres_estilos_da_prompts_distintos():
    prompts = {imagenes.construir_peticion("un faro", e, "1:1", 7)["prompt"]
               for e in ("anime", "oleo", "realismo")}
    assert len(prompts) == 3


def test_negativo_sin_repetidos():
    assert estilos.negativo_final("Photograph, texto, Text", "anime") == (
        "Photograph, texto, Text, photorealistic, 3d render, letters, words, typography, "
        "label, logo, watermark")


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
    marcado = imagenes.marcar_como_ia(buffer.getvalue(), "Stability Control Structure")
    assert "Generado con IA" in Image.open(io.BytesIO(marcado)).text["Comment"]


@pytest.mark.parametrize("descripcion,esperado", [
    ("Zapatillas blancas de lona, lisas, sobre un banco de madera en un parque", False),
    ("Botella de horchata artesanal sobre una mesa de madera clara", False),
    ("Zapatillas en un parque, sin gente", False),
    ("Bolso en una mesa, sin personas ni manos", False),
    ("Un modelo de zapatilla nuevo sobre fondo blanco", False),
    ("Zapatos cómodos al pie de un árbol", False),
    ("Grupo de amigos brindando con horchata en una terraza", True),
    ("Una persona corriendo", True),
    ("Niña con abrigo rojo", True),
    ("Una modelo con zapatillas blancas", True),
    ("Médica sonriendo en su consulta", True),
    ("A woman walking her dog", True),
])
def test_menciona_personas(descripcion, esperado):
    assert estilos.menciona_personas(descripcion) is esperado
