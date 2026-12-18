"""Generación de imágenes con Stability AI en Amazon Bedrock (R1, R2).

Las dos piezas que no dependen de AWS (montar la petición y leer la
respuesta) están separadas de la llamada para poder probarlas con pytest sin
gastar dinero.
"""

import base64
import colorsys
import io
import json
import random
import time
import unicodedata
from dataclasses import dataclass

from botocore.exceptions import BotoCoreError, ClientError
from PIL import Image, ImageDraw, ImageFilter, ImageFont, PngImagePlugin

from ventolera import aws, config, costes, estilos

# Relaciones de aspecto que admiten los dos modelos según la documentación
# de Bedrock (consultada el 18/12/2026), con el uso típico en la agencia.
ASPECTOS = {
    "1:1": "1:1 cuadrado (post)",
    "4:5": "4:5 vertical (feed)",
    "9:16": "9:16 vertical (stories)",
    "16:9": "16:9 horizontal (banner)",
    "3:2": "3:2 horizontal (foto)",
    "2:3": "2:3 vertical (cartel)",
    "5:4": "5:4 horizontal",
    "21:9": "21:9 panorámico (cabecera web)",
    "9:21": "9:21 vertical estrecho",
}

MAX_CARACTERES = 2000      # la API admite 10.000; para una pieza sobra con 2.000
SEMILLA_MAX = 4294967294   # el máximo que admiten los dos modelos


class ImagenFiltrada(Exception):
    """El filtro de Stability bloqueó la petición o la imagen."""


class ErrorGeneracion(Exception):
    """Bedrock devolvió un error. El mensaje ya está pensado para el usuario."""


@dataclass
class Resultado:
    png: bytes
    semilla: int
    segundos: float
    model_id: str
    coste_usd: float
    prompt: str
    negativo: str


def construir_peticion(descripcion, estilo_id, aspecto, semilla, negativo_usuario=""):
    """Comprueba los datos del formulario y monta el cuerpo de la petición."""
    descripcion = (descripcion or "").strip()
    if not descripcion:
        raise ValueError("Escribe una descripción de la imagen.")
    if len(descripcion) > MAX_CARACTERES:
        raise ValueError(f"La descripción no puede pasar de {MAX_CARACTERES} caracteres.")
    if estilo_id not in estilos.ESTILOS:
        raise ValueError(f"Estilo desconocido: {estilo_id}")
    if aspecto not in ASPECTOS:
        raise ValueError(f"Relación de aspecto no admitida: {aspecto}")
    if not 0 <= int(semilla) <= SEMILLA_MAX:
        raise ValueError(f"La semilla debe estar entre 0 y {SEMILLA_MAX}.")

    cuerpo = {
        "prompt": estilos.prompt_final(descripcion, estilo_id),
        "aspect_ratio": aspecto,
        "seed": int(semilla),  # 0 = el modelo elige una al azar
        "output_format": "png",
    }
    negativo = estilos.negativo_final(negativo_usuario or "", estilo_id)
    if negativo:
        cuerpo["negative_prompt"] = negativo
    return cuerpo


def leer_respuesta(datos):
    """Devuelve (bytes PNG, semilla) o lanza ImagenFiltrada.

    Stability indica en finish_reasons si filtró algo: None significa que todo
    fue bien; "Filter reason: prompt" o "Filter reason: output image", que su
    filtro de seguridad bloqueó la descripción o la imagen.
    """
    motivo = (datos.get("finish_reasons") or [None])[0]
    if motivo is not None:
        if motivo.startswith("Filter reason"):
            raise ImagenFiltrada(motivo)
        raise ErrorGeneracion(f"El modelo no pudo generar la imagen ({motivo}).")
    if not datos.get("images"):
        raise ErrorGeneracion("El modelo no devolvió ninguna imagen.")
    semilla = (datos.get("seeds") or [0])[0]
    return base64.b64decode(datos["images"][0]), int(semilla)


def mensaje_error(error):
    """Traduce los errores de Bedrock a un mensaje que entienda el usuario."""
    codigo = error.response.get("Error", {}).get("Code", "")
    if codigo in ("ThrottlingException", "ServiceQuotaExceededException"):
        return ("Bedrock está recibiendo demasiadas peticiones ahora mismo. "
                "Espera un minuto y vuelve a pulsar Generar; tu descripción sigue ahí.")
    if codigo == "AccessDeniedException":
        return ("La cuenta de AWS no tiene acceso a este modelo todavía. "
                "Avisa al administrador.")
    if codigo == "ValidationException":
        return "Bedrock rechazó la petición por un dato no válido."
    if codigo == "ModelTimeoutException":
        return "El modelo tardó demasiado en responder. Prueba otra vez."
    return f"Error de Bedrock ({codigo or 'desconocido'}). Prueba otra vez en unos minutos."


def generar(cuerpo, model_id):
    """Llama al modelo (o simula la llamada) y devuelve un Resultado."""
    if config.SIMULAR_BEDROCK:
        return _simular(cuerpo)
    if model_id not in costes.MODELOS_IMAGEN:
        raise ValueError(f"Modelo no permitido: {model_id}")

    inicio = time.time()
    try:
        respuesta = aws.bedrock().invoke_model(modelId=model_id, body=json.dumps(cuerpo))
    except ClientError as error:
        raise ErrorGeneracion(mensaje_error(error)) from error
    except BotoCoreError as error:  # sin conexión, tiempo de espera agotado...
        raise ErrorGeneracion("No se pudo conectar con Bedrock. Prueba otra vez.") from error
    png, semilla = leer_respuesta(json.loads(respuesta["body"].read()))
    return Resultado(
        png=png,
        semilla=semilla,
        segundos=round(time.time() - inicio, 1),
        model_id=model_id,
        coste_usd=costes.coste_imagen(model_id),
        prompt=cuerpo["prompt"],
        negativo=cuerpo.get("negative_prompt", ""),
    )


def marcar_como_ia(png, modelo_nombre):
    """Añade al PNG metadatos que dicen que la imagen está generada con IA.

    Es la parte técnica de la etiqueta "Generado con IA" (R11). Volver a
    guardar un PNG no pierde calidad.
    """
    imagen = Image.open(io.BytesIO(png))
    info = PngImagePlugin.PngInfo()
    info.add_text("Software", "Ventolera Studio")
    info.add_text("Comment", f"Generado con IA ({modelo_nombre}, Amazon Bedrock)")
    salida = io.BytesIO()
    imagen.save(salida, format="PNG", pnginfo=info)
    return salida.getvalue()


# --- Modo simulado -----------------------------------------------------------

_TAMANOS = {  # tamaño aproximado que devuelve Stable Image Core, reducido a la mitad
    "1:1": (512, 512), "4:5": (464, 576), "9:16": (384, 672), "16:9": (672, 384),
    "3:2": (624, 416), "2:3": (416, 624), "5:4": (576, 464), "21:9": (784, 336),
    "9:21": (336, 784),
}


def _simular(cuerpo):
    """Dibuja un degradado con una etiqueta. No llama a AWS ni cuesta nada.

    El color sale de la semilla, así se ve que dos semillas dan dos imágenes
    distintas y que la misma semilla repite la imagen.
    """
    semilla = cuerpo["seed"] or random.randint(1, SEMILLA_MAX)
    azar = random.Random(semilla)
    ancho, alto = _TAMANOS[cuerpo["aspect_ratio"]]
    tono = azar.random()
    arriba = [int(c * 255) for c in colorsys.hls_to_rgb(tono, 0.78, 0.55)]
    abajo = [int(c * 255) for c in colorsys.hls_to_rgb((tono + 0.12) % 1, 0.42, 0.45)]
    degradado = Image.linear_gradient("L").resize((ancho, alto))
    imagen = Image.composite(Image.new("RGB", (ancho, alto), tuple(abajo)),
                             Image.new("RGB", (ancho, alto), tuple(arriba)), degradado)
    # Dos círculos suaves para que no parezca un bloque plano.
    capa = Image.new("L", (ancho // 4, alto // 4), 0)
    trazo = ImageDraw.Draw(capa)
    for _ in range(2):
        x, y, r = azar.random() * ancho / 4, azar.random() * alto / 4, min(ancho, alto) / 10
        trazo.ellipse([x - r, y - r, x + r, y + r], fill=110)
    capa = capa.filter(ImageFilter.GaussianBlur(8)).resize((ancho, alto))
    imagen = Image.composite(Image.new("RGB", (ancho, alto), (255, 255, 255)), imagen, capa)
    # La fuente por defecto de Pillow no tiene tildes: las quito solo aquí.
    prompt = unicodedata.normalize("NFKD", cuerpo["prompt"]).encode("ascii", "ignore").decode()
    dibujo = ImageDraw.Draw(imagen, "RGBA")
    dibujo.rounded_rectangle([16, alto - 92, ancho - 16, alto - 16], radius=12,
                             fill=(10, 37, 64, 190))
    dibujo.text((30, alto - 82), "IMAGEN SIMULADA (sin Bedrock)", fill=(143, 211, 255),
                font=ImageFont.load_default(size=13))
    dibujo.multiline_text((30, alto - 62), _partir(prompt, (ancho - 60) // 8, 2),
                          fill=(255, 255, 255), font=ImageFont.load_default(size=14), spacing=4)
    salida = io.BytesIO()
    imagen.save(salida, format="PNG")
    return Resultado(
        png=salida.getvalue(),
        # Como el modelo real: con semilla 0 elige una al azar y la devuelve.
        semilla=semilla,
        segundos=0.0,
        model_id=costes.MODELO_SIMULADO,
        coste_usd=0.0,
        prompt=cuerpo["prompt"],
        negativo=cuerpo.get("negative_prompt", ""),
    )


def _partir(texto, ancho, maximo=14):
    lineas, linea = [], ""
    for palabra in texto.split():
        if len(linea) + len(palabra) + 1 > ancho:
            lineas.append(linea)
            linea = palabra
        else:
            linea = f"{linea} {palabra}".strip()
    lineas.append(linea)
    if len(lineas) > maximo:
        lineas = lineas[:maximo]
        lineas[-1] = lineas[-1][: ancho - 3] + "..."
    return "\n".join(lineas)
