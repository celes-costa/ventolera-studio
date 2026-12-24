"""Precios de los modelos que usa la aplicación.

Salen de la lista de precios pública de AWS (Price List API, región us-west-2),
consultada el 18/12/2026. Son precios sin impuestos. Si AWS los cambia, solo
hay que tocar este archivo.
"""

FECHA_PRECIOS = "18/12/2026"

# Modelos de imagen: precio por imagen en USD.
# Core y SD 3.5 Large pasaron a Legacy el 09/11/2026 y una cuenta nueva no
# puede usarlos (ver I10 y D18). Usamos los servicios de imagen de Stability,
# que siguen activos y se invocan con el perfil "us." (Oregón, Ohio y Virginia).
MODELOS_IMAGEN = {
    "us.stability.stable-image-control-structure-v1:0": {
        "nombre": "Stability Control Structure",
        "corto": "Solo texto",
        "precio_imagen": 0.07,
        "descripcion": "Genera a partir de la descripción. Modo por defecto.",
        "necesita_referencia": False,
    },
    "us.stability.stable-image-style-guide-v1:0": {
        "nombre": "Stability Style Guide",
        "corto": "Con imagen de referencia",
        "precio_imagen": 0.07,
        "descripcion": "Copia el estilo y los colores de una imagen que subes "
                       "(un moodboard o una pieza de la campaña).",
        "necesita_referencia": True,
    },
}

MODELO_IMAGEN_DEFECTO = "us.stability.stable-image-control-structure-v1:0"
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



# Modelos de texto: precio por token en USD, de la Price List API (18/12/2026).
# El razonamiento de Claude cuenta como salida. Cuál se usa lo deciden
# MODELO_TEXTO, MODELO_CORREGIR, MODELO_RESUMIR y REGION_TEXTO (config.py), para
# poder cambiarlo con un secreto.
# "esfuerzo" indica si el modelo acepta output_config.effort.
MODELOS_TEXTO = {
    # Londres, sin perfil (D20). La cuenta necesita un acceso extra de AWS (I16).
    "anthropic.claude-haiku-5-5": {
        "nombre": "Claude Haiku 5.5",
        "entrada": 0.11 / 1_000_000,
        "salida": 0.55 / 1_000_000,
        "esfuerzo": True,
    },
    # Perfil de EE. UU. desde Oregón: misma tarifa, pero esta cuenta no tiene acceso.
    "us.anthropic.claude-haiku-5-5": {
        "nombre": "Claude Haiku 5.5",
        "entrada": 0.11 / 1_000_000,
        "salida": 0.55 / 1_000_000,
        "esfuerzo": True,
    },
    # El que usa la app para expandir y variaciones (D21, D22, D39): sin ajuste de esfuerzo.
    "us.anthropic.claude-haiku-4-5-20251001-v1:0": {
        "nombre": "Claude Haiku 4.5",
        "entrada": 1.10 / 1_000_000,
        "salida": 5.50 / 1_000_000,
        "esfuerzo": False,
    },
    # Para corregir (10 de 10 errores frente a 8, D22) y resumir (D39); tres veces más caro.
    "us.anthropic.claude-sonnet-4-6": {
        "nombre": "Claude Sonnet 4.6",
        "entrada": 3.30 / 1_000_000,
        "salida": 16.50 / 1_000_000,
        "esfuerzo": False,
    },
    # Modelo de Amazon: no pasa por AWS Marketplace. Perfil de EE. UU. desde Oregón.
    # El razonamiento viene apagado por defecto y la app no lo enciende.
    "us.amazon.nova-2-lite-v1:0": {
        "nombre": "Amazon Nova 2 Lite",
        "entrada": 0.33 / 1_000_000,
        "salida": 2.75 / 1_000_000,
        "esfuerzo": False,
    },
}


def nombre_modelo_texto(model_id):
    if model_id == MODELO_SIMULADO:
        return "texto simulado"
    return MODELOS_TEXTO.get(model_id, {}).get("nombre", model_id)


def modelos_usados(modelo_de, operaciones):
    """Qué modelo hace qué: 'Claude Sonnet 4.6 para resumir y corregir; ...'.

    modelo_de es una función operación -> model_id, como en rango_coste_texto.
    """
    grupos = {}
    for operacion in operaciones:
        grupos.setdefault(nombre_modelo_texto(modelo_de(operacion)), []).append(operacion)
    if len(grupos) == 1:
        return next(iter(grupos))
    trozos = []
    for nombre, ops in grupos.items():
        lista = ops[0] if len(ops) == 1 else ", ".join(ops[:-1]) + " y " + ops[-1]
        trozos.append(f"{nombre} para {lista}")
    return "; ".join(trozos)


def coste_texto(model_id, tokens_entrada, tokens_salida):
    """Coste de una edición de texto. Una edición simulada no cuesta nada."""
    if model_id == MODELO_SIMULADO:
        return 0.0
    precio = MODELOS_TEXTO[model_id]
    return round(tokens_entrada * precio["entrada"] + tokens_salida * precio["salida"], 6)


# Tokens medios por operación en las baterías de R5 (sin razonamiento): resumir, de la
# del 24/12 (I64); el resto, de las del 19/12.
# Sirven para el coste orientativo que ve el redactor antes de pedir una edición.
TOKENS_MEDIDOS = {
    "resumir": (398, 55),
    "expandir": (267, 373),
    "corregir": (291, 81),
    "variaciones": (277, 283),
}


def rango_coste_texto(modelo_de):
    """(mínimo, máximo) del coste de una edición según la operación.

    modelo_de es una función operación -> model_id. Devuelve None si algún
    modelo no tiene precio en MODELOS_TEXTO.
    """
    costes_op = []
    for operacion, (entrada, salida) in TOKENS_MEDIDOS.items():
        modelo = modelo_de(operacion)
        if modelo not in MODELOS_TEXTO:
            return None
        costes_op.append(coste_texto(modelo, entrada, salida))
    return min(costes_op), max(costes_op)
