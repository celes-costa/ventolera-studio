"""Acceso a DynamoDB y S3.

Tablas (las crea scripts/crear_tablas.py):
- usuarios: una fila por usuario, con el hash bcrypt de la contraseña y el rol.
- activos: una fila por pieza (imagen o texto) con sus metadatos.
- versiones: una fila por versión de cada texto (clave: activo_id + version).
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


def gasto_del_dia(eventos):
    """Suma el coste de todas las llamadas a Bedrock de una lista de eventos."""
    return sum(float(e.get("coste_usd", 0)) for e in eventos)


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


def _listar_activos(tipo, orden="fecha"):
    """Todos los activos de un tipo, del más reciente al más antiguo.

    Uso Scan porque en el prototipo hay pocos cientos de piezas. Con miles,
    haría falta un índice secundario por tipo y fecha (ver DECISIONES.md).
    """
    activos, inicio = [], None
    while True:
        parametros = {
            "TableName": config.tabla("activos"),
            "FilterExpression": "#tipo = :t",
            "ExpressionAttributeNames": {"#tipo": "tipo"},
            "ExpressionAttributeValues": {":t": {"S": tipo}},
        }
        if inicio:
            parametros["ExclusiveStartKey"] = inicio
        respuesta = aws.dynamodb().scan(**parametros)
        activos += [aws.de_dynamo(i) for i in respuesta["Items"]]
        inicio = respuesta.get("LastEvaluatedKey")
        if not inicio:
            break
    return sorted(activos, key=lambda a: a.get(orden, a["fecha"]), reverse=True)


def listar_imagenes():
    return _listar_activos("imagen")


def url_firmada(s3_key, nombre_descarga=None):
    """URL temporal para ver o descargar una imagen privada de S3."""
    parametros = {"Bucket": config.BUCKET, "Key": s3_key}
    if nombre_descarga:
        parametros["ResponseContentDisposition"] = f'attachment; filename="{nombre_descarga}"'
    return aws.s3().generate_presigned_url(
        "get_object", Params=parametros, ExpiresIn=config.CADUCIDAD_URL_SEGUNDOS
    )



# --- Textos (bloque 2) ---------------------------------------------------------


class Conflicto(Exception):
    """Otra persona guardó una versión nueva del mismo texto mientras tanto."""


def obtener_activo(activo_id):
    respuesta = aws.dynamodb().get_item(
        TableName=config.tabla("activos"), Key={"activo_id": {"S": activo_id}})
    item = respuesta.get("Item")
    return aws.de_dynamo(item) if item else None


def listar_textos():
    """Todos los textos, primero los que se han tocado hace menos."""
    return _listar_activos("texto", orden="actualizado")


def listar_versiones(activo_id):
    """Versiones de un texto, de la más nueva a la más antigua."""
    versiones, inicio = [], None
    while True:
        parametros = {
            "TableName": config.tabla("versiones"),
            "KeyConditionExpression": "activo_id = :a",
            "ExpressionAttributeValues": {":a": {"S": activo_id}},
            "ScanIndexForward": False,
        }
        if inicio:
            parametros["ExclusiveStartKey"] = inicio
        respuesta = aws.dynamodb().query(**parametros)
        versiones += [aws.de_dynamo(i) for i in respuesta["Items"]]
        inicio = respuesta.get("LastEvaluatedKey")
        if not inicio:
            return versiones


def crear_texto(usuario, titulo, cliente, texto, marcas=()):
    """Crea el texto con su v1. Devuelve el activo."""
    exigir(usuario, "editar_texto")
    from ventolera import textos   # import local: textos no depende de datos

    fecha = ahora_utc()
    activo = {
        "activo_id": uuid.uuid4().hex,
        "tipo": "texto",
        "titulo": titulo.strip(),
        "cliente": cliente.strip(),
        "marcas": [m.strip() for m in marcas if m.strip()],
        "autor": usuario["usuario"],
        "autor_nombre": usuario["nombre"],
        "fecha": fecha,
        "actualizado": fecha,
        "estado": "borrador",
        "version_actual": 1,
        "texto_actual": texto.strip(),
    }
    aws.dynamodb().put_item(TableName=config.tabla("activos"), Item=aws.a_dynamo(activo))
    version = textos.nueva_version(0, texto, "inicial", usuario)
    _escribir_version(activo["activo_id"], version, fecha)
    registrar_evento(usuario["usuario"], "texto_creado", activo_id=activo["activo_id"])
    return activo


def guardar_version(usuario, activo_id, version):
    """Guarda una versión preparada con textos.nueva_version (R6, R7).

    Bloqueo optimista: la versión N+1 solo se escribe si no existe todavía. Si
    dos personas aceptan cambios a la vez sobre la misma versión, la segunda
    recibe Conflicto y no pisa a la primera.
    """
    exigir(usuario, "editar_texto")
    fecha = ahora_utc()
    _escribir_version(activo_id, version, fecha)
    aws.dynamodb().update_item(
        TableName=config.tabla("activos"),
        Key={"activo_id": {"S": activo_id}},
        UpdateExpression="SET version_actual = :v, texto_actual = :t, actualizado = :f",
        # Por si una escritura más antigua llegara tarde: nunca hacia atrás.
        ConditionExpression="version_actual < :v",
        ExpressionAttributeValues=aws.a_dynamo(
            {":v": version["version"], ":t": version["texto"], ":f": fecha}),
    )
    registrar_evento(usuario["usuario"], "version_guardada", activo_id=activo_id,
                     version=version["version"], origen=version["origen"])
    return version


def _escribir_version(activo_id, version, fecha):
    item = {"activo_id": activo_id, "fecha": fecha, **version}
    try:
        aws.dynamodb().put_item(
            TableName=config.tabla("versiones"),
            Item=aws.a_dynamo(item),
            ConditionExpression="attribute_not_exists(version)",
        )
    except aws.dynamodb().exceptions.ConditionalCheckFailedException as error:
        raise Conflicto(f"Ya existe la versión {version['version']}.") from error
