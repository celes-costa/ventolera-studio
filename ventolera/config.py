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

# Las URL de descarga de S3 caducan a los 15 minutos (R3).
CADUCIDAD_URL_SEGUNDOS = 15 * 60

# La agencia está en Valencia: el "día" del límite diario es el de Madrid.
ZONA_HORARIA = ZoneInfo("Europe/Madrid")


def tabla(nombre):
    """Nombre completo de una tabla de DynamoDB, por ejemplo ventolera_usuarios."""
    return f"{PREFIJO_TABLAS}{nombre}"
