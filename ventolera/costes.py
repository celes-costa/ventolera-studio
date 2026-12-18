"""Precios de los modelos que usa la aplicación.

Salen de la lista de precios pública de AWS (Price List API, región us-west-2),
consultada el 18/12/2026. Son precios sin impuestos. Si AWS los cambia, solo
hay que tocar este archivo.
"""

FECHA_PRECIOS = "18/12/2026"

# Modelos de imagen: precio por imagen en USD.
MODELOS_IMAGEN = {
    "stability.stable-image-core-v1:1": {
        "nombre": "Stable Image Core",
        "corto": "Core",
        "precio_imagen": 0.04,
        "descripcion": "Rápido y el más barato. Modelo por defecto.",
    },
    "stability.sd3-5-large-v1:0": {
        "nombre": "Stable Diffusion 3.5 Large",
        "corto": "SD 3.5 Large",
        "precio_imagen": 0.08,
        "descripcion": "Más detalle, el doble de caro.",
    },
}

MODELO_IMAGEN_DEFECTO = "stability.stable-image-core-v1:1"
MODELO_SIMULADO = "simulado"


def coste_imagen(model_id):
    """Coste estimado de una imagen. Una imagen simulada no cuesta nada."""
    if model_id == MODELO_SIMULADO:
        return 0.0
    return MODELOS_IMAGEN[model_id]["precio_imagen"]


def formato_usd(cantidad):
    """0.04 -> '0,04 USD' (coma decimal, como en la memoria)."""
    texto = f"{cantidad:.4f}".rstrip("0")
    if texto.endswith("."):
        texto += "00"
    elif len(texto.split(".")[1]) < 2:
        texto += "0"
    return texto.replace(".", ",") + " USD"


def formato_segundos(segundos):
    return f"{segundos:.1f}".replace(".", ",") + " s"
