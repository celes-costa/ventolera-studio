"""Crea las tablas de DynamoDB del caso practico 3.

Se ejecuta UNA vez en AWS CloudShell (consola de AWS, region us-west-2), que ya
usa los permisos de tu usuario administrador. Asi no hace falta guardar claves
de administrador en tu equipo.

    python3 crear_tablas.py

(Sube el archivo a CloudShell con Actions > Upload file.)

Todas las tablas son bajo demanda (se paga por peticion) y se cifran con la
clave gestionada por AWS aws/dynamodb, cuyo uso queda registrado en CloudTrail.
Si una tabla ya existe, la salta.
"""

import boto3
from botocore.exceptions import ClientError

REGION = "us-west-2"

# nombre: (clave de particion, clave de ordenacion o None)
TABLAS = {
    "ventolera_usuarios": (("usuario", "S"), None),
    "ventolera_activos": (("activo_id", "S"), None),
    "ventolera_versiones": (("activo_id", "S"), ("version", "N")),
    "ventolera_comentarios": (("activo_id", "S"), ("fecha_id", "S")),
    # Eventos por dia: auditoria, costes e incidentes de moderacion.
    # Agrupar por dia facilita contar el limite diario por usuario.
    "ventolera_eventos": (("dia", "S"), ("fecha_id", "S")),
}

dynamodb = boto3.client("dynamodb", region_name=REGION)

for nombre, (particion, ordenacion) in TABLAS.items():
    claves = [{"AttributeName": particion[0], "KeyType": "HASH"}]
    atributos = [{"AttributeName": particion[0], "AttributeType": particion[1]}]
    if ordenacion:
        claves.append({"AttributeName": ordenacion[0], "KeyType": "RANGE"})
        atributos.append({"AttributeName": ordenacion[0], "AttributeType": ordenacion[1]})
    try:
        dynamodb.create_table(
            TableName=nombre,
            KeySchema=claves,
            AttributeDefinitions=atributos,
            BillingMode="PAY_PER_REQUEST",
            # Sin KMSMasterKeyId: usa la clave gestionada por AWS (aws/dynamodb).
            SSESpecification={"Enabled": True, "SSEType": "KMS"},
            Tags=[{"Key": "proyecto", "Value": "caso3-ventolera"}],
        )
        print(f"Creando {nombre}...")
    except ClientError as error:
        if error.response["Error"]["Code"] == "ResourceInUseException":
            print(f"{nombre} ya existe, la salto")
            continue
        raise

for nombre in TABLAS:
    dynamodb.get_waiter("table_exists").wait(TableName=nombre)
    tabla = dynamodb.describe_table(TableName=nombre)["Table"]
    cifrado = tabla.get("SSEDescription", {})
    print(f"{nombre}: {tabla['TableStatus']}, cifrado {cifrado.get('SSEType')} "
          f"{cifrado.get('Status')}")

print("\nListo. Pasame estas lineas para la evidencia de R10.")
