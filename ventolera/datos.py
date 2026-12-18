"""Acceso a DynamoDB y S3.

Tablas (las crea scripts/crear_tablas.py):
- usuarios: una fila por usuario, con el hash bcrypt de la contraseña y el rol.
- activos: una fila por pieza (de momento, imágenes) con sus metadatos.
- eventos: registro de auditoría y de costes, agrupado por día.

Las imágenes van al bucket privado de S3, que cifra cada objeto con SSE-KMS
(clave gestionada aws/s3, configurada en el bucket). Solo se descargan con
URL prefirmadas que caducan a los 15 minutos.
"""

import uuid
from datetime import datetime, timezone

from ventolera import aws, config
from ventolera.permisos import exigir

# --- Utilidades --------------------------------------------------------------


def ahora_utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def hoy():
    """Fecha de hoy en Madrid, en formato AAAA-MM-DD."""
    return datetime.now(config.ZONA_HORARIA).date().isoformat()


def _id_ordenable():
    # Fecha + trozo aleatorio: ordena por tiempo y no choca si dos usuarios
    # escriben en el mismo segundo.
    return f"{ahora_utc()}#{uuid.uuid4().hex[:8]}"


def titulo_corto(texto, maximo=70):
    """Primeras palabras de la descripción, sin cortar ninguna por la mitad."""
    texto = " ".join(texto.split())
    if len(texto) <= maximo:
        return texto
    return texto[:maximo].rsplit(" ", 1)[0].rstrip(",.;:") + "…"


# --- Usuarios ----------------------------------------------------------------


def obtener_usuario(usuario):
    respuesta = aws.dynamodb().get_item(
        TableName=config.tabla("usuarios"),
        Key={"usuario": {"S": usuario}},
    )
    item = respuesta.get("Item")
    return aws.de_dynamo(item) if item else None


def guardar_usuario(datos):
    aws.dynamodb().put_item(TableName=config.tabla("usuarios"), Item=aws.a_dynamo(datos))


# --- Eventos (auditoría y costes) -------------------------------------------


def registrar_evento(usuario, tipo, **detalles):
    """Guarda un evento. Nunca guardo contraseñas ni claves aquí."""
    evento = {"dia": hoy(), "fecha_id": _id_ordenable(), "usuario": usuario, "tipo": tipo}
    evento.update({k: v for k, v in detalles.items() if v is not None})
    aws.dynamodb().put_item(TableName=config.tabla("eventos"), Item=aws.a_dynamo(evento))
    return evento


def eventos_del_dia(dia=None):
    """Todos los eventos de un día (una consulta por partición, con paginación)."""
    eventos, inicio = [], None
    while True:
        parametros = {
            "TableName": config.tabla("eventos"),
            "KeyConditionExpression": "#dia = :d",
            "ExpressionAttributeNames": {"#dia": "dia"},
            "ExpressionAttributeValues": {":d": {"S": dia or hoy()}},
        }
        if inicio:
            parametros["ExclusiveStartKey"] = inicio
        respuesta = aws.dynamodb().query(**parametros)
        eventos += [aws.de_dynamo(i) for i in respuesta["Items"]]
        inicio = respuesta.get("LastEvaluatedKey")
        if not inicio:
            return eventos


def imagenes_generadas_hoy(usuario):
    """Imágenes reales (no simuladas) que ha generado el usuario hoy."""
    return sum(
        1 for e in eventos_del_dia()
        if e["usuario"] == usuario and e["tipo"] == "imagen_generada"
        and e.get("modelo") != "simulado"
    )


# --- Imágenes ----------------------------------------------------------------


def guardar_imagen(usuario, resultado, *, descripcion, estilo, aspecto, modelo_nombre,
                   semilla_aleatoria=False):
    """Sube el PNG a S3, crea el activo en DynamoDB y registra el coste.

    Devuelve el activo guardado. Comprueba el permiso otra vez aquí, en el
    servidor, aunque la página ya lo haya hecho.
    """
    exigir(usuario, "generar_imagen")
    activo_id = uuid.uuid4().hex
    fecha = ahora_utc()
    s3_key = f"imagenes/{fecha[:7]}/{activo_id}.png"

    aws.s3().put_object(
        Bucket=config.BUCKET,
        Key=s3_key,
        Body=resultado.png,
        ContentType="image/png",
        # Metadatos visibles en S3: ayudan a saber de dónde sale cada archivo.
        Metadata={"autor": usuario["usuario"], "generado-con-ia": "si"},
    )

    activo = {
        "activo_id": activo_id,
        "tipo": "imagen",
        "titulo": titulo_corto(descripcion),
        "autor": usuario["usuario"],
        "autor_nombre": usuario["nombre"],
        "fecha": fecha,
        "descripcion": descripcion.strip(),
        "prompt_modelo": resultado.prompt,
        "negative_prompt": resultado.negativo,
        "estilo": estilo,
        "aspecto": aspecto,
        "modelo": resultado.model_id,
        "modelo_nombre": modelo_nombre,
        "semilla": resultado.semilla,
        "semilla_aleatoria": semilla_aleatoria,
        "segundos": resultado.segundos,
        "coste_usd": resultado.coste_usd,
        "s3_key": s3_key,
        "estado": "borrador",
    }
    aws.dynamodb().put_item(TableName=config.tabla("activos"), Item=aws.a_dynamo(activo))
    registrar_evento(
        usuario["usuario"], "imagen_generada",
        activo_id=activo_id, modelo=resultado.model_id,
        coste_usd=resultado.coste_usd, segundos=resultado.segundos,
    )
    return activo


def listar_imagenes():
    """Todas las imágenes, de la más nueva a la más antigua.

    Uso Scan porque en el prototipo hay pocos cientos de piezas. Con miles,
    haría falta un índice secundario por tipo y fecha (ver DECISIONES.md).
    """
    imagenes, inicio = [], None
    while True:
        parametros = {
            "TableName": config.tabla("activos"),
            "FilterExpression": "#tipo = :t",
            "ExpressionAttributeNames": {"#tipo": "tipo"},
            "ExpressionAttributeValues": {":t": {"S": "imagen"}},
        }
        if inicio:
            parametros["ExclusiveStartKey"] = inicio
        respuesta = aws.dynamodb().scan(**parametros)
        imagenes += [aws.de_dynamo(i) for i in respuesta["Items"]]
        inicio = respuesta.get("LastEvaluatedKey")
        if not inicio:
            break
    return sorted(imagenes, key=lambda a: a["fecha"], reverse=True)


def url_firmada(s3_key, nombre_descarga=None):
    """URL temporal para ver o descargar una imagen privada de S3."""
    parametros = {"Bucket": config.BUCKET, "Key": s3_key}
    if nombre_descarga:
        parametros["ResponseContentDisposition"] = f'attachment; filename="{nombre_descarga}"'
    return aws.s3().generate_presigned_url(
        "get_object", Params=parametros, ExpiresIn=config.CADUCIDAD_URL_SEGUNDOS
    )

