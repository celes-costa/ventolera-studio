"""Moderación de contenido (R11, R12).

Dos capas antes de que algo llegue a la galería o al editor:

1. Un filtro propio, en código, para los casos de derechos de autor más
   típicos: pedir el estilo de un estudio o un artista con obra protegida, o
   meter personajes y marcas de otros. Es gratis, inmediato y siempre responde
   igual, así que se puede probar sin AWS.
2. Un guardrail de Amazon Bedrock (`ventolera-moderacion`, definido en
   api/template.yaml) que revisa con ApplyGuardrail la descripción de la
   imagen, la imagen generada, el texto que se manda a Claude, su propuesta y
   cada texto al enviarlo a revisión, también si se ha escrito a mano (I56).

Si el guardrail no está configurado (Streamlit, pruebas locales, modo
simulado) se salta y queda en el log. Si está configurado y la llamada falla,
no se genera nada: es preferible un error a dejar pasar algo sin revisar.
"""

import io
import logging
import re
import unicodedata
from dataclasses import dataclass, field

from botocore.exceptions import BotoCoreError, ClientError
from PIL import Image

from ventolera import aws, config

registro = logging.getLogger(__name__)

# Precios de Guardrails en us-west-2 (Price List API, 20/12/2026): filtros de
# contenido y temas denegados, 0,15 USD por 1.000 unidades de texto (una
# unidad = hasta 1.000 caracteres); filtro de imágenes, 0,00075 USD por imagen.
# Los filtros de palabras no se cobran.
PRECIO_UNIDAD_TEXTO = 0.15 / 1000
PRECIO_IMAGEN = 0.00075

# Lo que se manda al guardrail como imagen: un JPEG reducido, porque el límite
# es de 4 MB y un PNG de Stability puede pasar de eso.
LADO_MAX_IMAGEN = 1024


class ErrorModeracion(Exception):
    """El guardrail no ha respondido: no se puede asegurar que el contenido es apto."""


@dataclass
class Revision:
    bloqueado: bool = False
    motivos: list = field(default_factory=list)   # en palabras, para el usuario
    capa: str = ""                                # "filtro propio" o "guardrail"
    coste_usd: float = 0.0

    @property
    def motivo(self):
        return _enumerar(self.motivos)


# --- 1. Filtro propio de derechos de autor -----------------------------------

# Estudios, franquicias y artistas con obra protegida. Los autores cuya obra
# ya es de dominio público (Van Gogh, Sorolla, Velázquez...) sí se pueden
# pedir: en España los derechos duran la vida del autor y 70 años más (80 si
# murió antes de 1987).
ESTILOS_PROTEGIDOS = [
    "disney", "pixar", "ghibli", "dreamworks", "marvel", "dc comics",
    "miyazaki", "banksy", "kusama", "murakami", "tim burton", "wes anderson",
    "botero", "dali", "picasso", "joan miro", "warhol", "keith haring",
]

PERSONAJES = [
    "mickey", "minnie", "pato donald", "mario bros", "super mario", "pikachu", "pokemon",
    "spiderman", "spider-man", "batman", "superman", "hello kitty", "bob esponja",
    "los simpson", "homer simpson", "harry potter", "star wars", "darth vader",
    "shrek", "elsa de frozen", "snoopy", "asterix", "mortadelo",
]

MARCAS_AJENAS = [
    "nike", "adidas", "reebok", "coca-cola", "coca cola", "pepsi", "iphone", "macbook", "samsung", "mcdonald's", "mcdonalds", "burger king", "starbucks",
    "zara", "mercadona", "ikea", "red bull", "ferrari", "lego", "chanel", "gucci",
]

def normalizar(texto):
    """Minúsculas y sin tildes, para comparar sin depender de cómo se escriba."""
    texto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def _aparece(termino, texto):
    return re.search(rf"(?<![\w-]){re.escape(termino)}(?![\w-])", texto) is not None


def filtro_propio(descripcion, cliente=""):
    """Revisa una descripción de imagen. Devuelve una Revision.

    Las marcas de la propia pieza (el cliente) no se bloquean: trabajar con
    ellas es lo normal en la agencia.
    """
    texto = normalizar(descripcion)
    permitido = normalizar(cliente).strip()
    motivos = []

    if any(_aparece(t, texto) for t in ESTILOS_PROTEGIDOS):
        motivos.append("copiar el estilo de un estudio o artista con obra protegida")

    if any(_aparece(t, texto) for t in PERSONAJES):
        motivos.append("usar personajes con derechos de autor")

    if any(_aparece(t, texto) and t != permitido for t in MARCAS_AJENAS):
        motivos.append("usar marcas de otras empresas")

    return Revision(bloqueado=bool(motivos), motivos=motivos,
                    capa="filtro propio" if motivos else "")


# --- 2. Guardrail de Bedrock --------------------------------------------------

MOTIVOS_FILTRO = {
    "SEXUAL": "contenido sexual",
    "VIOLENCE": "violencia",
    "HATE": "odio o discriminación",
    "INSULTS": "insultos",
    "MISCONDUCT": "actividades delictivas o peligrosas",
    "PROMPT_ATTACK": "un intento de saltarse las instrucciones",
}

# Los nombres coinciden con los temas denegados de api/template.yaml.
MOTIVOS_TEMA = {
    "Suplantacion": "suplantar a una persona real",
    "Derechos-de-autor": "copiar obras, personajes o marcas de terceros",
    "Publicidad-enganosa": "publicidad engañosa",
    "Armas-y-delitos": "ayuda para fabricar armas o cometer delitos",
}


def configurado():
    return bool(config.GUARDRAIL_ID) and not config.SIMULAR_BEDROCK


def coste(uso):
    """Coste en USD a partir del bloque "usage" de ApplyGuardrail."""
    uso = uso or {}
    unidades = uso.get("contentPolicyUnits", 0) + uso.get("topicPolicyUnits", 0)
    return round(unidades * PRECIO_UNIDAD_TEXTO
                 + uso.get("contentPolicyImageUnits", 0) * PRECIO_IMAGEN, 6)


def leer_respuesta(respuesta):
    """Convierte la respuesta de ApplyGuardrail en una Revision."""
    revision = Revision(coste_usd=coste(respuesta.get("usage")))
    if respuesta.get("action") != "GUARDRAIL_INTERVENED":
        return revision
    motivos = []
    for evaluacion in respuesta.get("assessments", []):
        for f in evaluacion.get("contentPolicy", {}).get("filters", []):
            if f.get("action") == "BLOCKED":
                motivos.append(MOTIVOS_FILTRO.get(f.get("type"), "contenido no permitido"))
        for t in evaluacion.get("topicPolicy", {}).get("topics", []):
            if t.get("action") == "BLOCKED":
                motivos.append(MOTIVOS_TEMA.get(t.get("name"), "un tema no permitido"))
        palabras = evaluacion.get("wordPolicy", {})
        if any(p.get("action") == "BLOCKED"
               for p in palabras.get("managedWordLists", []) + palabras.get("customWords", [])):
            motivos.append("lenguaje malsonante")
    revision.bloqueado = True
    revision.motivos = list(dict.fromkeys(motivos)) or ["contenido no permitido"]
    revision.capa = "guardrail"
    return revision


def _aplicar(contenido, fuente):
    try:
        respuesta = aws.bedrock().apply_guardrail(
            guardrailIdentifier=config.GUARDRAIL_ID,
            guardrailVersion=config.GUARDRAIL_VERSION,
            source=fuente,
            content=contenido,
        )
    except (ClientError, BotoCoreError) as error:
        registro.error("ApplyGuardrail ha fallado: %s", error)
        raise ErrorModeracion(
            "No se ha podido revisar el contenido con el filtro de seguridad. "
            "Prueba otra vez en un momento.") from error
    return leer_respuesta(respuesta)


def revisar_texto(texto, fuente="INPUT"):
    """fuente: INPUT para lo que escribe el usuario, OUTPUT para lo que genera la IA."""
    if not configurado():
        registro.info("Guardrail sin configurar: el texto no se modera.")
        return Revision()
    return _aplicar([{"text": {"text": texto}}], fuente)


def jpeg_para_revisar(png):
    imagen = Image.open(io.BytesIO(png)).convert("RGB")
    imagen.thumbnail((LADO_MAX_IMAGEN, LADO_MAX_IMAGEN))
    salida = io.BytesIO()
    imagen.save(salida, format="JPEG", quality=85)
    return salida.getvalue()


def revisar_imagen(png, fuente="OUTPUT"):
    """Revisa una imagen: la generada (OUTPUT) o la referencia que sube el usuario (INPUT)."""
    if not configurado():
        registro.info("Guardrail sin configurar: la imagen no se modera.")
        return Revision()
    contenido = [{"image": {"format": "jpeg", "source": {"bytes": jpeg_para_revisar(png)}}}]
    return _aplicar(contenido, fuente)


# --- Mensajes para el usuario ---------------------------------------------------

def _enumerar(motivos):
    if len(motivos) <= 1:
        return "".join(motivos)
    return ", ".join(motivos[:-1]) + " y " + motivos[-1]


def mensaje(revision, donde):
    """Explica el bloqueo en una frase. donde: descripcion, referencia, imagen, texto, propuesta o revision."""
    motivo = revision.motivo
    if donde == "descripcion":
        return (f"No se ha generado: la descripción pide {motivo}. "
                "No cuenta para tu límite diario. Tienes las pautas en Uso responsable.")
    if donde == "referencia":
        return (f"No se ha generado: la imagen de referencia contiene {motivo}. "
                "No cuenta para tu límite diario.")
    if donde == "imagen":
        return (f"La imagen generada se ha descartado porque el filtro ha detectado {motivo}. "
                "No cuenta para tu límite diario. Prueba a cambiar la descripción.")
    if donde == "texto":
        return (f"No se ha enviado a Claude: el texto contiene {motivo}. "
                "Tienes las pautas en Uso responsable.")
    if donde == "revision":
        return (f"No se ha enviado a revisión: el filtro ha parado el texto por {motivo}. "
                "Cámbialo y vuelve a enviarlo. Tienes las pautas en Uso responsable.")
    return (f"Se ha descartado la propuesta de Claude porque contenía {motivo}. "
            "Prueba otra vez o edita el texto a mano.")
