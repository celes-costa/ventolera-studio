"""Clientes de AWS compartidos por toda la aplicación.

Uso clientes de boto3 (no "resources") porque se pueden compartir entre
sesiones de Streamlit sin problemas de hilos. Se crean una sola vez por
proceso. Las credenciales las busca boto3 en las variables de entorno.
"""

import os
from decimal import Decimal
from functools import lru_cache

import boto3
from boto3.dynamodb.types import TypeDeserializer, TypeSerializer
from botocore.config import Config

from ventolera import config

# Reintentos con espera creciente si Bedrock limita las peticiones (R14).
# El modo "standard" de botocore reintenta los errores de cuota, como
# ThrottlingException, hasta el número de intentos indicado.
_REINTENTOS = Config(
    retries={"max_attempts": 4, "mode": "standard"},
    read_timeout=120,  # una imagen puede tardar varios segundos
)


@lru_cache
def bedrock():
    return boto3.client("bedrock-runtime", region_name=config.REGION, config=_REINTENTOS)


@lru_cache
def bedrock_texto():
    """Cliente de Bedrock para Claude, que puede estar en otra región (I14)."""
    return boto3.client("bedrock-runtime", region_name=config.REGION_TEXTO, config=_REINTENTOS)


@lru_cache
def dynamodb():
    return boto3.client("dynamodb", region_name=config.REGION)


@lru_cache
def s3():
    # Firma v4 (la que exige S3 para objetos cifrados con KMS) y endpoint de la
    # región. Sin endpoint regional, las URL prefirmadas salen con el genérico
    # s3.amazonaws.com, que en un bucket recién creado redirige a Oregón y la
    # firma deja de valer: la imagen no carga (ITERACIONES.md, I7).
    endpoint = None if os.getenv("AWS_ENDPOINT_URL") else f"https://s3.{config.REGION}.amazonaws.com"
    return boto3.client(
        "s3",
        region_name=config.REGION,
        endpoint_url=endpoint,
        config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
    )


# --- Conversión entre diccionarios de Python y el formato de DynamoDB -------

_serializador = TypeSerializer()
_deserializador = TypeDeserializer()


def _a_decimal(valor):
    # DynamoDB no acepta float: los guardo como Decimal.
    if isinstance(valor, float):
        return Decimal(str(valor))
    if isinstance(valor, dict):
        return {k: _a_decimal(v) for k, v in valor.items()}
    if isinstance(valor, list):
        return [_a_decimal(v) for v in valor]
    return valor


def _de_decimal(valor):
    if isinstance(valor, Decimal):
        return int(valor) if valor == valor.to_integral_value() else float(valor)
    if isinstance(valor, dict):
        return {k: _de_decimal(v) for k, v in valor.items()}
    if isinstance(valor, list):
        return [_de_decimal(v) for v in valor]
    return valor


def a_dynamo(datos):
    return {k: _serializador.serialize(_a_decimal(v)) for k, v in datos.items()}


def de_dynamo(item):
    return {k: _de_decimal(_deserializador.deserialize(v)) for k, v in item.items()}
