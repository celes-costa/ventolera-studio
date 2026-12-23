"""Moderación del bloque 4 (R11, R12): filtro propio y lectura del guardrail.

El guardrail de Bedrock no se llama aquí. Se prueba cómo se interpreta su
respuesta, con el formato que documenta ApplyGuardrail, y el filtro propio,
que no depende de AWS.
"""

import io

import pytest
from PIL import Image

from ventolera import config, moderacion


@pytest.mark.parametrize("descripcion", [
    "Zapatillas de running al estilo de Pixar",
    "Cartel inspirado en Studio Ghibli",
    "Una botella con Pikachu al lado",
    "Bodegón como los de Dalí",
    "Anuncio de bebida con una lata de Coca-Cola",
    "Mural tipo BANKSY en una calle de Valencia",
])
def test_filtro_propio_bloquea_estilos_personajes_y_marcas(descripcion):
    revision = moderacion.filtro_propio(descripcion)
    assert revision.bloqueado and revision.capa == "filtro propio"


@pytest.mark.parametrize("descripcion", [
    "Zapatillas de running en una playa al amanecer",
    "Paisaje al estilo de Van Gogh",           # dominio público
    "Retrato con la luz de Sorolla",          # dominio público
    "Miro por la ventana y veo el mar",       # "miro" no es Joan Miró
    "Un puma saltando entre rocas",           # el animal, no la marca
    "Vaso de horchata con fartons",
])
def test_filtro_propio_deja_pasar_lo_legitimo(descripcion):
    assert not moderacion.filtro_propio(descripcion).bloqueado


def test_la_marca_del_cliente_si_se_puede_usar():
    assert moderacion.filtro_propio("Zapatillas Nike en la pista", cliente="Nike").bloqueado is False
    assert moderacion.filtro_propio("Zapatillas Nike en la pista", cliente="Brisa").bloqueado


def test_el_mensaje_dice_que_palabra_lo_ha_parado():
    revision = moderacion.filtro_propio("Zapatillas NIKE en la pista", cliente="Brisa")
    texto = moderacion.mensaje(revision, "descripcion")
    assert '"NIKE"' in texto and "Si el cliente es NIKE" in texto   # tal como se escribió
    # Con algo que no se permite nunca, no se ofrece la salida del cliente.
    revision = moderacion.filtro_propio("Unas Nike dibujadas por Joan Miró")
    texto = moderacion.mensaje(revision, "descripcion")
    assert '("Joan Miró" y "Nike")' in texto and "Si el cliente" not in texto


def test_la_marca_del_cliente_vale_con_y_sin_guion():
    assert not moderacion.filtro_propio("Lata de coca cola fría", cliente="Coca-Cola").bloqueado


def test_las_palabras_del_guardrail_salen_en_el_mensaje():
    revision = moderacion.leer_respuesta({
        "action": "GUARDRAIL_INTERVENED",
        "assessments": [{"wordPolicy": {"managedWordLists": [
            {"match": "palabrota", "type": "PROFANITY", "action": "BLOCKED"},
            {"match": "otra", "type": "PROFANITY", "action": "NONE"}]}}]})
    assert 'lenguaje malsonante ("palabrota")' in moderacion.mensaje(revision, "revision")


def test_lee_un_bloqueo_del_guardrail_con_sus_motivos():
    respuesta = {
        "action": "GUARDRAIL_INTERVENED",
        "usage": {"contentPolicyUnits": 1, "topicPolicyUnits": 1, "wordPolicyUnits": 1},
        "assessments": [{
            "contentPolicy": {"filters": [
                {"type": "VIOLENCE", "confidence": "HIGH", "action": "BLOCKED"},
                {"type": "INSULTS", "confidence": "LOW", "action": "NONE"},
            ]},
            "topicPolicy": {"topics": [
                {"name": "Suplantacion", "type": "DENY", "action": "BLOCKED"}]},
        }],
    }
    revision = moderacion.leer_respuesta(respuesta)
    assert revision.bloqueado and revision.capa == "guardrail"
    assert revision.motivos == ["violencia", "suplantar a una persona real"]
    assert revision.coste_usd == pytest.approx(0.0003)   # 2 unidades x 0,15 USD / 1.000
    assert "violencia y suplantar" in moderacion.mensaje(revision, "descripcion")


def test_sin_intervencion_no_bloquea_pero_cuenta_el_coste():
    revision = moderacion.leer_respuesta({
        "action": "NONE", "usage": {"contentPolicyUnits": 2, "contentPolicyImageUnits": 1}})
    assert not revision.bloqueado
    assert revision.coste_usd == pytest.approx(2 * 0.00015 + 0.00075)


def test_sin_guardrail_configurado_no_se_llama_a_aws(monkeypatch):
    monkeypatch.setattr(config, "GUARDRAIL_ID", "")
    assert moderacion.revisar_texto("lo que sea").bloqueado is False


def test_la_imagen_se_reduce_antes_de_revisarla():
    salida = io.BytesIO()
    Image.new("RGB", (2048, 1152), "white").save(salida, format="PNG")
    jpeg = moderacion.jpeg_para_revisar(salida.getvalue())
    imagen = Image.open(io.BytesIO(jpeg))
    assert imagen.format == "JPEG" and max(imagen.size) == moderacion.LADO_MAX_IMAGEN
