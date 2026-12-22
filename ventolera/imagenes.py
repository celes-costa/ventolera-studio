"""Generación de imágenes con Stability AI en Amazon Bedrock (R1, R2).

Usa dos servicios de imagen de Stability (ver D18):

- Control Structure: genera la imagen que dice el prompt respetando la
  estructura de una imagen base. Con una base lisa (un "lienzo neutro") y una
  influencia muy baja, en la práctica es texto a imagen. El tamaño del lienzo
  fija el formato de la imagen.
- Style Guide: genera la imagen del prompt con el estilo y los colores de una
  imagen de referencia que sube el usuario.

Las piezas que no dependen de AWS (montar la petición y leer la respuesta)
están separadas de la llamada para poder probarlas con pytest sin gastar.
"""

import base64
import colorsys
import io
import json
import random
import time
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

from botocore.exceptions import BotoCoreError, ClientError
from PIL import Image, ImageDraw, ImageFilter, ImageFont, PngImagePlugin

from ventolera import aws, config, costes, estilos

# Relaciones de aspecto que admite Style Guide según la documentación de
# Bedrock (consultada el 18/12/2026), con el uso típico en la agencia.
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
SEMILLA_MAX = 4294967294   # el máximo que admiten los dos servicios

# Lienzo de Control Structure para cada formato: unos 1 Mpx, lados múltiplos de
# 64. La imagen sale del tamaño del lienzo (comprobado el 18/12 en CloudShell).
LIENZOS = {
    "1:1": (1024, 1024), "4:5": (896, 1120), "5:4": (1120, 896),
    "9:16": (768, 1344), "16:9": (1344, 768), "2:3": (832, 1216),
    "3:2": (1216, 832), "9:21": (640, 1536), "21:9": (1536, 640),
}
# Influencia del lienzo: 0,1 dio una foto natural en la prueba (I10).
INFLUENCIA_LIENZO = 0.1
FIDELIDAD_DEFECTO = 0.5     # parecido al estilo de la referencia (0 a 1)
MAX_PIXELES_REFERENCIA = 1024 * 1024   # la API admite 9,4 Mpx; más no aporta
LADO_MINIATURA = 640        # sobra para las tarjetas de la galería (I50)


def miniatura(png):
    """Copia pequeña en WebP para las listas. El PNG original no se toca."""
    with Image.open(io.BytesIO(png)) as original:
        copia = original.convert("RGB")
    copia.thumbnail((LADO_MINIATURA, LADO_MINIATURA))
    salida = io.BytesIO()
    copia.save(salida, format="WEBP", quality=80)
    return salida.getvalue()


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


@lru_cache(maxsize=None)
def lienzo_neutro(aspecto):
    """PNG gris con un degradado suave, en base64, del tamaño del formato."""
    ancho, alto = LIENZOS[aspecto]
    degradado = Image.linear_gradient("L").resize((ancho, alto)).point(lambda v: 110 + v // 4)
    salida = io.BytesIO()
    degradado.convert("RGB").save(salida, format="PNG")
    return base64.b64encode(salida.getvalue()).decode()


def preparar_referencia(datos):
    """Comprueba la imagen de referencia que sube el usuario y la deja lista.

    Devuelve el PNG en base64, reducido a 1 Mpx como mucho. Lanza ValueError
    con un mensaje para el usuario si la imagen no sirve.
    """
    try:
        imagen = Image.open(io.BytesIO(datos))
        imagen.load()
    except Exception as error:  # Pillow lanza varios tipos según el archivo
        raise ValueError("La imagen de referencia no se puede abrir. "
                         "Sube un PNG, JPG o WEBP.") from error
    if imagen.format not in ("PNG", "JPEG", "WEBP"):
        raise ValueError("La imagen de referencia debe ser PNG, JPG o WEBP.")
    ancho, alto = imagen.size
    if min(ancho, alto) < 64:
        raise ValueError("La imagen de referencia es demasiado pequeña (mínimo 64 px por lado).")
    if not 1 / 2.5 <= ancho / alto <= 2.5:
        raise ValueError("La imagen de referencia es demasiado alargada "
                         "(la proporción debe estar entre 1:2,5 y 2,5:1).")
    if ancho * alto > MAX_PIXELES_REFERENCIA:
        escala = (MAX_PIXELES_REFERENCIA / (ancho * alto)) ** 0.5
        imagen = imagen.resize((max(64, int(ancho * escala)), max(64, int(alto * escala))))
    salida = io.BytesIO()
    imagen.convert("RGB").save(salida, format="PNG")
    return base64.b64encode(salida.getvalue()).decode()


def construir_peticion(descripcion, estilo_id, aspecto, semilla, negativo_usuario="",
                       modelo=costes.MODELO_IMAGEN_DEFECTO, referencia=None,
                       fidelidad=FIDELIDAD_DEFECTO, diversidad=False):
    """Comprueba los datos del formulario y monta el cuerpo de la petición.

    referencia es el resultado de preparar_referencia() y solo hace falta con
    Style Guide.
    """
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
    if modelo not in costes.MODELOS_IMAGEN:
        raise ValueError(f"Modelo no permitido: {modelo}")

    cuerpo = {
        "prompt": estilos.prompt_final(descripcion, estilo_id, diversidad),
        "seed": int(semilla),  # 0 = el modelo elige una al azar
        "output_format": "png",
    }
    if costes.MODELOS_IMAGEN[modelo]["necesita_referencia"]:
        if not referencia:
            raise ValueError("Sube una imagen de referencia para copiar su estilo.")
        if not 0 <= float(fidelidad) <= 1:
            raise ValueError("El parecido con la referencia debe estar entre 0 y 1.")
        cuerpo.update(image=referencia, aspect_ratio=aspecto, fidelity=float(fidelidad))
    else:
        cuerpo.update(image=lienzo_neutro(aspecto), control_strength=INFLUENCIA_LIENZO)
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
    if codigo == "ResourceNotFoundException":
        # Es lo que devolvían Core y SD 3.5 Large al pasar a Legacy (I10).
        return ("Este modelo ya no está disponible en Bedrock para esta cuenta. "
                "Avisa al administrador.")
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



def _simular(cuerpo):
    """Dibuja un degradado con una etiqueta. No llama a AWS ni cuesta nada.

    El color sale de la semilla, así se ve que dos semillas dan dos imágenes
    distintas y que la misma semilla repite la imagen.
    """
    semilla = cuerpo["seed"] or random.randint(1, SEMILLA_MAX)
    azar = random.Random(semilla)
    if "aspect_ratio" in cuerpo:  # Style Guide: el formato va en la petición
        ancho, alto = LIENZOS[cuerpo["aspect_ratio"]]
    else:                         # Control Structure: el del lienzo
        ancho, alto = Image.open(io.BytesIO(base64.b64decode(cuerpo["image"]))).size
    ancho, alto = ancho // 2, alto // 2  # a la mitad, para que pese poco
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
