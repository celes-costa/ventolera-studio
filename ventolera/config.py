"""Configuración de la aplicación.

Todo sale de variables de entorno. En local se leen del archivo .env y en
Streamlit Community Cloud de los secretos de la app (Streamlit copia las
claves de primer nivel de secrets.toml como variables de entorno). Así las
credenciales nunca están en el código ni en GitHub.
"""

import os
from zoneinfo import ZoneInfo

try:
    from dotenv import load_dotenv
except ImportError:  # en CloudShell no hace falta: no hay archivo .env
    pass
else:
    load_dotenv()


def _entero(nombre, defecto):
    valor = os.getenv(nombre)
    return int(valor) if valor else defecto


REGION = os.getenv("AWS_DEFAULT_REGION", "us-west-2")
BUCKET = os.getenv("VENTOLERA_BUCKET", "")
PREFIJO_TABLAS = os.getenv("VENTOLERA_PREFIJO_TABLAS", "ventolera_")

# Límite de imágenes por usuario y día. Protege el presupuesto de AWS, porque
# la demo la puede usar cualquiera que tenga las credenciales de prueba.
LIMITE_IMAGENES_DIA = _entero("LIMITE_IMAGENES_DIA", 10)

# Con SIMULAR_BEDROCK=1 la app no llama a Bedrock: dibuja una imagen de
# prueba y no cuesta nada. Sirve para probar pantallas, S3 y DynamoDB mientras
# AWS termina de verificar la cuenta. En la demo siempre está desactivado.
SIMULAR_BEDROCK = os.getenv("SIMULAR_BEDROCK", "0") == "1"

# Modelo de Claude para editar textos (bloque 2) y región donde se llama.
# Esta cuenta no tiene acceso a Haiku 5.5 (ni en EE. UU. ni en Londres, I14 e
# I16), así que se usa Haiku 4.5 con el perfil de EE. UU. desde Oregón (D21).
# Para volver a Haiku 5.5 en Londres basta con MODELO_TEXTO=anthropic.claude-haiku-5-5
# y REGION_TEXTO=eu-west-2. Debe estar en costes.MODELOS_TEXTO y en la política de IAM.
MODELO_TEXTO = os.getenv("MODELO_TEXTO", "us.anthropic.claude-haiku-4-5-20251001-v1:0")
REGION_TEXTO = os.getenv("REGION_TEXTO", "us-west-2")
# Corregir va con Sonnet 4.6: en la batería de R5 arregla 10 de 10 errores
# sembrados frente a 8 de Haiku 4.5, por unos 0,0023 USD (D22). Tiene que poder
# llamarse desde REGION_TEXTO.
MODELO_CORREGIR = os.getenv("MODELO_CORREGIR", "us.anthropic.claude-sonnet-4-6")
# Resumir también (D39): Haiku se quedaba en un 35 % en uno de los cinco textos y
# R5 pide acortar al menos un 40 %.
MODELO_RESUMIR = os.getenv("MODELO_RESUMIR", "us.anthropic.claude-sonnet-4-6")


def modelo_texto(operacion):
    """Modelo de Claude que hace cada operación de texto."""
    propios = {"corregir": MODELO_CORREGIR, "resumir": MODELO_RESUMIR}
    return propios.get(operacion, MODELO_TEXTO)

# Las URL de descarga de S3 caducan a los 15 minutos (R3).
CADUCIDAD_URL_SEGUNDOS = 15 * 60

# La agencia está en Valencia: el "día" del límite diario es el de Madrid.
ZONA_HORARIA = ZoneInfo("Europe/Madrid")


def tabla(nombre):
    """Nombre completo de una tabla de DynamoDB, por ejemplo ventolera_usuarios."""
    return f"{PREFIJO_TABLAS}{nombre}"

# Guardrail de Bedrock para moderar textos e imágenes (bloque 4, R12). Lo crea
# api/template.yaml y la plantilla pasa su id y su versión a la Lambda. Sin id
# (Streamlit, pruebas locales) la moderación con Bedrock se salta.
GUARDRAIL_ID = os.getenv("VENTOLERA_GUARDRAIL_ID", "")
GUARDRAIL_VERSION = os.getenv("VENTOLERA_GUARDRAIL_VERSION", "DRAFT")
