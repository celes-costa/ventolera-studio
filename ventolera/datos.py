"""Acceso a DynamoDB y S3.

Tablas (las crea scripts/crear_tablas.py):
- usuarios: una fila por usuario, con el hash bcrypt de la contraseña y el rol.
- activos: una fila por pieza (imagen o texto) con sus metadatos.
- versiones: una fila por versión de cada texto (clave: activo_id + version).
- comentarios: comentarios y actividad de cada pieza (clave: activo_id + fecha_id).
- eventos: registro de auditoría y de costes, agrupado por día.

Las imágenes van al bucket privado de S3, que cifra cada objeto con SSE-KMS
(clave gestionada aws/s3, configurada en el bucket). Solo se descargan con
URL prefirmadas que caducan a los 15 minutos.
"""

import logging
import re
import time
import unicodedata
import uuid
from datetime import datetime, timezone

from ventolera import aws, config, imagenes, revision
from ventolera.permisos import PermisoDenegado, exigir

# --- Utilidades --------------------------------------------------------------


def ahora_utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def hoy():
    """Fecha de hoy en Madrid, en formato AAAA-MM-DD."""
    return datetime.now(config.ZONA_HORARIA).date().isoformat()


def _id_ordenable():
    # Fecha con microsegundos + trozo aleatorio: ordena por tiempo (también dos
    # escrituras seguidas del mismo usuario) y no choca si dos usuarios escriben
    # a la vez.
    fecha = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    return f"{fecha}#{uuid.uuid4().hex[:8]}"


def titulo_corto(texto, maximo=70):
    """Primeras palabras de la descripción, sin cortar ninguna por la mitad."""
    texto = " ".join(texto.split())
    if len(texto) <= maximo:
        return texto
    return texto[:maximo].rsplit(" ", 1)[0].rstrip(",.;:") + "…"


def nombre_archivo(pieza):
    """Nombre con el que se descarga una pieza: cliente, título y formato o versión (I59).

    Solo letras sin tilde, números y guiones, para que valga en cualquier sistema.
    """
    def limpio(texto, maximo):
        texto = unicodedata.normalize("NFD", (texto or "").lower())
        texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
        texto = re.sub(r"[^a-z0-9]+", "-", texto).strip("-")
        # Sin cortar una palabra por la mitad, salvo que sea una sola.
        return texto if len(texto) <= maximo else texto[:maximo + 1].rsplit("-", 1)[0][:maximo]

    if pieza["tipo"] == "imagen":
        final, extension = limpio(pieza.get("aspecto"), 10), "png"
    else:
        final, extension = f"v{pieza['version_actual']}", "txt"
    partes = [limpio(pieza.get("cliente"), 30), limpio(pieza.get("titulo"), 40), final]
    return "_".join(p for p in partes if p) + f".{extension}"


# --- Usuarios ----------------------------------------------------------------


def obtener_usuario(usuario):
    respuesta = aws.dynamodb().get_item(
        TableName=config.tabla("usuarios"),
        Key={"usuario": {"S": usuario}},
    )
    item = respuesta.get("Item")
    return aws.de_dynamo(item) if item else None


def nombres_usuarios():
    """{usuario: nombre} para el registro de actividad. Solo esas dos columnas: nunca el hash."""
    nombres, inicio = {}, None
    while True:
        parametros = {"TableName": config.tabla("usuarios"),
                      "ProjectionExpression": "usuario, nombre"}
        if inicio:
            parametros["ExclusiveStartKey"] = inicio
        respuesta = aws.dynamodb().scan(**parametros)
        for item in respuesta["Items"]:
            u = aws.de_dynamo(item)
            nombres[u["usuario"]] = u.get("nombre", u["usuario"])
        inicio = respuesta.get("LastEvaluatedKey")
        if not inicio:
            return nombres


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
    """Suma el coste de todas las llamadas a Bedrock de una lista de eventos.

    Incluye lo que cobra el guardrail por revisar cada texto o imagen (bloque 4).
    """
    return sum(float(e.get("coste_usd", 0)) + float(e.get("coste_moderacion_usd", 0))
               for e in eventos)


def imagenes_generadas_hoy(usuario):
    """Imágenes reales (no simuladas) que ha generado el usuario hoy."""
    return sum(
        1 for e in eventos_del_dia()
        if e["usuario"] == usuario and e["tipo"] == "imagen_generada"
        and e.get("modelo") != "simulado"
    )


# --- Imágenes ----------------------------------------------------------------


def guardar_imagen(usuario, resultado, *, descripcion, estilo, aspecto, modelo_nombre,
                   semilla_aleatoria=False, cliente="", briefing="", coste_moderacion_usd=0,
                   diversidad=False, sustituye_a=""):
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
    mini_key = _subir_miniatura(s3_key, resultado.png)

    activo = {
        "activo_id": activo_id,
        "tipo": "imagen",
        "titulo": titulo_corto(descripcion),
        "autor": usuario["usuario"],
        "autor_nombre": usuario["nombre"],
        "fecha": fecha,
        "descripcion": descripcion.strip(),
        "cliente": (cliente or "").strip(),
        "briefing": (briefing or "").strip()[:revision.MAX_BRIEFING],
        "prompt_modelo": resultado.prompt,
        "negative_prompt": resultado.negativo,
        "estilo": estilo,
        "aspecto": aspecto,
        "modelo": resultado.model_id,
        "modelo_nombre": modelo_nombre,
        "semilla": resultado.semilla,
        "semilla_aleatoria": semilla_aleatoria,
        # None: se pidió, pero la descripción no habla de personas (I48).
        "diversidad": None if diversidad is None else bool(diversidad),
        "segundos": resultado.segundos,
        "coste_usd": resultado.coste_usd,
        "s3_key": s3_key,
        "estado": "borrador",
        "comentarios_abiertos": 0,
    }
    if mini_key:
        activo["mini_key"] = mini_key
    if sustituye_a:
        activo["sustituye_a"] = sustituye_a   # la imagen devuelta que rehace (I49)
    aws.dynamodb().put_item(TableName=config.tabla("activos"), Item=aws.a_dynamo(activo))
    registrar_evento(
        usuario["usuario"], "imagen_generada",
        activo_id=activo_id, modelo=resultado.model_id,
        coste_usd=resultado.coste_usd, segundos=resultado.segundos,
        coste_moderacion_usd=coste_moderacion_usd or None,
    )
    return activo


def _subir_miniatura(s3_key, png):
    """Guarda la copia pequeña junto al PNG y devuelve su clave (I50).

    Si falla, devuelve None: la imagen se ve igual, solo que tarda más.
    """
    mini_key = s3_key.removesuffix(".png") + "_mini.webp"
    try:
        aws.s3().put_object(
            Bucket=config.BUCKET, Key=mini_key, Body=imagenes.miniatura(png),
            ContentType="image/webp", Metadata={"generado-con-ia": "si"})
    except Exception:
        logging.getLogger(__name__).exception("No se ha podido crear la miniatura")
        return None
    return mini_key


def completar_miniaturas(piezas, maximo=3):
    """Crea la miniatura de las imágenes anteriores a I50, unas pocas cada vez.

    Así no hay que lanzar ningún script: las antiguas se completan solas al
    abrir las listas y ninguna petición se alarga demasiado.
    """
    pendientes = [p for p in piezas if p["tipo"] == "imagen" and p.get("s3_key") and not p.get("mini_key")]
    dynamodb = aws.dynamodb()
    for p in pendientes[:maximo]:
        try:
            objeto = aws.s3().get_object(Bucket=config.BUCKET, Key=p["s3_key"])
            mini_key = _subir_miniatura(p["s3_key"], objeto["Body"].read())
            if not mini_key:
                continue
            # La condición evita crear de nuevo una ficha que se acaba de borrar.
            dynamodb.update_item(
                TableName=config.tabla("activos"), Key={"activo_id": {"S": p["activo_id"]}},
                UpdateExpression="SET mini_key = :m", ConditionExpression="attribute_exists(activo_id)",
                ExpressionAttributeValues={":m": {"S": mini_key}})
            p["mini_key"] = mini_key
        except Exception:
            logging.getLogger(__name__).exception("Miniatura pendiente de %s", p["activo_id"])


def _listar_activos(tipo=None, orden="fecha"):
    """Todos los activos de un tipo (o todos), del más reciente al más antiguo.

    Uso Scan porque en el prototipo hay pocos cientos de piezas. Con miles,
    haría falta un índice secundario por tipo y fecha (ver DECISIONES.md).
    """
    activos, inicio = [], None
    while True:
        parametros = {"TableName": config.tabla("activos")}
        if tipo:
            parametros.update({
                "FilterExpression": "#tipo = :t",
                "ExpressionAttributeNames": {"#tipo": "tipo"},
                "ExpressionAttributeValues": {":t": {"S": tipo}},
            })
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


_SEGUNDOS_REUTILIZAR = 10 * 60   # los enlaces caducan a los 15 minutos
_enlaces = {}                    # s3_key -> (enlace, momento en que se firmó)


def url_para_ver(s3_key):
    """Enlace temporal para ver una imagen, el mismo durante 10 minutos (D11).

    Si el enlace cambiase en cada petición, el navegador descargaría otra vez
    la misma imagen al cambiar de página (I50).
    """
    ahora = time.monotonic()
    enlace, firmado = _enlaces.get(s3_key, (None, 0))
    if enlace is None or ahora - firmado > _SEGUNDOS_REUTILIZAR:
        enlace = url_firmada(s3_key, guardar_en_navegador=True)
        _enlaces[s3_key] = (enlace, ahora)
    return enlace


def url_firmada(s3_key, nombre_descarga=None, guardar_en_navegador=False):
    """URL temporal para ver o descargar una imagen privada de S3."""
    parametros = {"Bucket": config.BUCKET, "Key": s3_key}
    if guardar_en_navegador:
        parametros["ResponseCacheControl"] = f"private, max-age={_SEGUNDOS_REUTILIZAR}"
    if nombre_descarga:
        parametros["ResponseContentDisposition"] = f'attachment; filename="{nombre_descarga}"'
    return aws.s3().generate_presigned_url(
        "get_object", Params=parametros, ExpiresIn=config.CADUCIDAD_URL_SEGUNDOS
    )



def borrar_pieza(usuario, pieza):
    """Borra una pieza en borrador o con cambios pedidos (I35).

    Como en cambiar_estado, solo se borra si sigue tal como la vio el usuario:
    si otra persona la ha enviado o editado mientras tanto, lanza Conflicto.
    Se borran la ficha, sus versiones, sus comentarios y, si es una imagen, el
    PNG de S3. El evento queda en el registro con el título, para la auditoría.
    """
    revision.comprobar_borrar(pieza, usuario)
    activo_id = pieza["activo_id"]
    valores = {":e": pieza["estado"]}
    condicion = "estado = :e"
    if pieza.get("version_actual") is not None:
        condicion += " AND version_actual = :v"
        valores[":v"] = pieza["version_actual"]
    dynamodb = aws.dynamodb()
    try:
        dynamodb.delete_item(
            TableName=config.tabla("activos"), Key={"activo_id": {"S": activo_id}},
            ConditionExpression=condicion, ExpressionAttributeValues=aws.a_dynamo(valores))
    except dynamodb.exceptions.ConditionalCheckFailedException as error:
        raise Conflicto("La pieza ha cambiado mientras la mirabas.") from error

    for v in listar_versiones(activo_id):
        dynamodb.delete_item(TableName=config.tabla("versiones"), Key=aws.a_dynamo(
            {"activo_id": activo_id, "version": v["version"]}))
    for c in listar_comentarios(activo_id):
        dynamodb.delete_item(TableName=config.tabla("comentarios"), Key=aws.a_dynamo(
            {"activo_id": activo_id, "fecha_id": c["fecha_id"]}))
    if pieza.get("s3_key"):
        aws.s3().delete_object(Bucket=config.BUCKET, Key=pieza["s3_key"])
    if pieza.get("mini_key"):
        aws.s3().delete_object(Bucket=config.BUCKET, Key=pieza["mini_key"])
    if pieza.get("sustituye_a"):
        _soltar_sustituida(pieza)
    registrar_evento(usuario["usuario"], "pieza_borrada", activo_id=activo_id,
                     tipo_pieza=pieza["tipo"], estado=pieza["estado"],
                     titulo=titulo_corto(pieza.get("titulo") or "", 60))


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


def crear_texto(usuario, titulo, cliente, texto, marcas=(), briefing=""):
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
        "briefing": briefing.strip()[:revision.MAX_BRIEFING],
        "comentarios_abiertos": 0,
    }
    aws.dynamodb().put_item(TableName=config.tabla("activos"), Item=aws.a_dynamo(activo))
    version = textos.nueva_version(0, texto, "inicial", usuario)
    _escribir_version(activo["activo_id"], version, fecha)
    registrar_evento(usuario["usuario"], "texto_creado", activo_id=activo["activo_id"])
    return activo


def guardar_version(usuario, activo_id, version):
    """Guarda una versión preparada con textos.nueva_version (R6, R7, R9).

    Bloqueo optimista: la versión N+1 solo se escribe si no existe todavía. Si
    dos personas aceptan cambios a la vez sobre la misma versión, la segunda
    recibe Conflicto y no pisa a la primera. La versión y la ficha del texto se
    escriben en una transacción: o se guardan las dos o ninguna.

    Un texto en revisión no se edita. Si estaba aprobado o con cambios
    pedidos, la versión nueva lo devuelve a borrador (la aprobación anterior
    queda en version_aprobada y en el registro).
    """
    exigir(usuario, "editar_texto")
    activo = obtener_activo(activo_id)
    estado_previo = activo.get("estado", "borrador")
    revision.estado_tras_editar(estado_previo)
    fecha = ahora_utc()
    dynamodb = aws.dynamodb()
    try:
        dynamodb.transact_write_items(TransactItems=[
            {"Put": {
                "TableName": config.tabla("versiones"),
                "Item": aws.a_dynamo({"activo_id": activo_id, "fecha": fecha, **version}),
                "ConditionExpression": "attribute_not_exists(version)",
            }},
            {"Update": {
                "TableName": config.tabla("activos"),
                "Key": {"activo_id": {"S": activo_id}},
                "UpdateExpression": ("SET version_actual = :v, texto_actual = :t, "
                                     "actualizado = :f, estado = :borrador"),
                # Nunca hacia atrás, y nunca mientras alguien lo está revisando.
                "ConditionExpression": "version_actual < :v AND estado <> :revision",
                "ExpressionAttributeValues": aws.a_dynamo({
                    ":v": version["version"], ":t": version["texto"], ":f": fecha,
                    ":borrador": "borrador", ":revision": "en_revision"}),
            }},
        ])
    except dynamodb.exceptions.TransactionCanceledException as error:
        if obtener_activo(activo_id).get("estado") == "en_revision":
            raise revision.ErrorRevision(
                "Alguien ha enviado este texto a revisión mientras tanto. "
                "Retíralo de revisión si necesitas editarlo.") from error
        raise Conflicto(f"Ya existe la versión {version['version']}.") from error
    registrar_evento(usuario["usuario"], "version_guardada", activo_id=activo_id,
                     version=version["version"], origen=version["origen"])
    if estado_previo in ("aprobado", "rechazado"):
        _anotar(activo, usuario, "vuelve_a_borrador", version["version"])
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


# --- Revisión, comentarios y encargo del cliente (bloque 3) -----------------------


def listar_piezas():
    """Imágenes y textos juntos, para las listas de pendientes de Inicio."""
    return _listar_activos()


def cambiar_estado(usuario, pieza, accion, comentario="", coste_moderacion_usd=None):
    """Aplica una acción del flujo de revisión (R9) y la deja registrada.

    `pieza` es la ficha tal como la vio el usuario. La escritura solo se acepta
    si la pieza sigue en ese estado (y, en los textos, en esa versión): si otra
    persona la ha movido mientras tanto, lanza Conflicto y no cambia nada (R7).
    `coste_moderacion_usd` es lo que ha costado revisar el texto al enviarlo (I56).
    """
    revision.comprobar(pieza, usuario, accion, comentario)
    regla = revision.ACCIONES[accion]
    fecha = ahora_utc()
    version = pieza.get("version_actual")
    valores = {":desde": regla["desde"], ":hacia": regla["hacia"], ":f": fecha,
               ":u": usuario["usuario"], ":n": usuario["nombre"]}
    cambios = ["estado = :hacia", "estado_fecha = :f", "estado_por = :u",
               "estado_por_nombre = :n", "actualizado = :f"]
    condicion = "estado = :desde"
    if version is not None:
        condicion += " AND version_actual = :v"
        valores[":v"] = version
    if accion == "enviar":
        cambios.append("enviado = :f")
    if accion == "aprobar":
        cambios += ["aprobado_fecha = :f", "aprobado_por_nombre = :n"]
        if version is not None:
            cambios.append("version_aprobada = :v")
    expresion = "SET " + ", ".join(cambios)
    if accion == "deshacer_aprobacion":
        # Deja de constar como aprobada; quién la aprobó sigue en la actividad.
        expresion += " REMOVE aprobado_fecha, aprobado_por_nombre, version_aprobada"
    try:
        aws.dynamodb().update_item(
            TableName=config.tabla("activos"),
            Key={"activo_id": {"S": pieza["activo_id"]}},
            UpdateExpression=expresion,
            ConditionExpression=condicion,
            ExpressionAttributeValues=aws.a_dynamo(valores),
        )
    except aws.dynamodb().exceptions.ConditionalCheckFailedException as error:
        raise Conflicto("La pieza ha cambiado mientras la revisabas.") from error

    if accion == "enviar" and pieza.get("sustituye_a"):
        _marcar_sustituida(pieza)

    # Primero la actividad ("aprobó la v3") y después el comentario que la acompaña.
    _anotar(pieza, usuario, accion, version)
    if comentario.strip():
        comentar(usuario, pieza, comentario, version)
    registrar_evento(usuario["usuario"], "estado_cambiado", activo_id=pieza["activo_id"],
                     accion=accion, desde=regla["desde"], hacia=regla["hacia"],
                     version=version, coste_moderacion_usd=coste_moderacion_usd)
    return {**pieza, "estado": regla["hacia"]}


def _marcar_sustituida(nueva):
    """Al enviar una imagen rehecha, la anterior sale de los pendientes (I49).

    Si la anterior ya no existe o ha cambiado de estado, no hay nada que marcar.
    """
    dynamodb = aws.dynamodb()
    try:
        dynamodb.update_item(
            TableName=config.tabla("activos"),
            Key={"activo_id": {"S": nueva["sustituye_a"]}},
            UpdateExpression="SET sustituida_por = :n",
            ConditionExpression="estado = :r",
            ExpressionAttributeValues=aws.a_dynamo(
                {":n": nueva["activo_id"], ":r": "rechazado"}),
        )
    except dynamodb.exceptions.ConditionalCheckFailedException:
        pass


def _soltar_sustituida(borrada):
    """Si se borra la imagen nueva, la anterior vuelve a estar pendiente (I49)."""
    dynamodb = aws.dynamodb()
    try:
        dynamodb.update_item(
            TableName=config.tabla("activos"),
            Key={"activo_id": {"S": borrada["sustituye_a"]}},
            UpdateExpression="REMOVE sustituida_por",
            ConditionExpression="sustituida_por = :n",
            ExpressionAttributeValues=aws.a_dynamo({":n": borrada["activo_id"]}),
        )
    except dynamodb.exceptions.ConditionalCheckFailedException:
        pass


def guardar_ajustes_texto(usuario, pieza, tono, marcas):
    """Tono de marca y nombres que Claude no puede perder (R5), guardados con el texto (I49)."""
    exigir(usuario, "editar_texto")
    revision.estado_tras_editar(pieza["estado"])
    dynamodb = aws.dynamodb()
    try:
        dynamodb.update_item(
            TableName=config.tabla("activos"),
            Key={"activo_id": {"S": pieza["activo_id"]}},
            UpdateExpression="SET tono = :t, marcas = :m",
            ConditionExpression="estado = :e",
            ExpressionAttributeValues=aws.a_dynamo({
                ":t": tono.strip(), ":m": [m.strip() for m in marcas if m.strip()],
                ":e": pieza["estado"]}),
        )
    except dynamodb.exceptions.ConditionalCheckFailedException as error:
        raise Conflicto("La pieza ha cambiado mientras editabas los ajustes.") from error
    registrar_evento(usuario["usuario"], "ajustes_editados", activo_id=pieza["activo_id"])


def comentar(usuario, pieza, texto, version=None):
    """Añade un comentario a la pieza. Nunca se sobrescribe ninguno."""
    exigir(usuario, "comentar")
    texto = texto.strip()
    if not texto:
        raise revision.ErrorRevision("El comentario está vacío.")
    if len(texto) > revision.MAX_COMENTARIO:
        raise revision.ErrorRevision(
            f"El comentario no puede pasar de {revision.MAX_COMENTARIO} caracteres.")
    comentario = {
        "activo_id": pieza["activo_id"], "fecha_id": _id_ordenable(), "fecha": ahora_utc(),
        "tipo": "comentario", "autor": usuario["usuario"], "autor_nombre": usuario["nombre"],
        "rol": usuario["rol"], "texto": texto, "version": version, "resuelto": False,
    }
    _poner_comentario(comentario)
    _sumar_abiertos(pieza["activo_id"], 1)
    registrar_evento(usuario["usuario"], "comentario", activo_id=pieza["activo_id"],
                     version=version)
    return comentario


def listar_comentarios(activo_id):
    """Comentarios y actividad de una pieza, del más antiguo al más nuevo."""
    comentarios, inicio = [], None
    while True:
        parametros = {
            "TableName": config.tabla("comentarios"),
            "KeyConditionExpression": "activo_id = :a",
            "ExpressionAttributeValues": {":a": {"S": activo_id}},
        }
        if inicio:
            parametros["ExclusiveStartKey"] = inicio
        respuesta = aws.dynamodb().query(**parametros)
        comentarios += [aws.de_dynamo(i) for i in respuesta["Items"]]
        inicio = respuesta.get("LastEvaluatedKey")
        if not inicio:
            return comentarios


def resolver_comentario(usuario, pieza, comentario, resuelto=True):
    """Marca un comentario como resuelto (o lo reabre)."""
    if not revision.puede_resolver(comentario, pieza, usuario):
        raise PermisoDenegado("Solo quien escribió el comentario, el autor de la pieza o el "
                              "administrador pueden resolverlo.")
    try:
        aws.dynamodb().update_item(
            TableName=config.tabla("comentarios"),
            Key={"activo_id": {"S": pieza["activo_id"]},
                 "fecha_id": {"S": comentario["fecha_id"]}},
            UpdateExpression="SET resuelto = :r, resuelto_por_nombre = :n",
            # Si otra persona ya lo marcó igual, no cuento dos veces.
            ConditionExpression="resuelto <> :r",
            ExpressionAttributeValues=aws.a_dynamo({":r": resuelto, ":n": usuario["nombre"]}),
        )
    except aws.dynamodb().exceptions.ConditionalCheckFailedException:
        return
    _sumar_abiertos(pieza["activo_id"], -1 if resuelto else 1)
    registrar_evento(usuario["usuario"], "comentario_resuelto" if resuelto else
                     "comentario_reabierto", activo_id=pieza["activo_id"])


def guardar_briefing(usuario, pieza, briefing, cliente=None):
    """Encargo del cliente (briefing) de la pieza: lo edita su autor o el administrador.

    Solo en borrador o con cambios pedidos: si se pudiera cambiar después, quedaría
    aprobado algo distinto de lo que se revisó (I46). La escritura lleva la misma
    condición, por si alguien envía la pieza mientras tanto (R7).
    """
    if not revision.es_autor_o_admin(pieza, usuario):
        raise PermisoDenegado("Solo el autor de la pieza o el administrador editan el encargo.")
    if not revision.puede_editar_encargo(pieza, usuario):
        raise revision.ErrorRevision(
            "El encargo y el cliente no se cambian con la pieza en revisión o aprobada.")
    if len(briefing.strip()) > revision.MAX_BRIEFING:
        raise revision.ErrorRevision(
            f"El encargo no puede pasar de {revision.MAX_BRIEFING} caracteres.")
    valores = {":b": briefing.strip(), ":e": pieza["estado"]}
    cambios = ["briefing = :b"]
    if cliente is not None:
        valores[":c"] = cliente.strip()
        cambios.append("cliente = :c")
    dynamodb = aws.dynamodb()
    try:
        dynamodb.update_item(
            TableName=config.tabla("activos"),
            Key={"activo_id": {"S": pieza["activo_id"]}},
            UpdateExpression="SET " + ", ".join(cambios),
            ConditionExpression="estado = :e",
            ExpressionAttributeValues=aws.a_dynamo(valores),
        )
    except dynamodb.exceptions.ConditionalCheckFailedException as error:
        raise Conflicto("La pieza ha cambiado mientras editabas el encargo.") from error
    registrar_evento(usuario["usuario"], "briefing_editado", activo_id=pieza["activo_id"])


def anotar_descarga(usuario, pieza):
    """La descarga queda en el registro y en la actividad de la pieza (I59).

    Si después se deshace la aprobación, así se sabe a quién hay que avisar.
    """
    _anotar(pieza, usuario, "descargar", pieza.get("version_actual"))
    registrar_evento(usuario["usuario"], "descarga", activo_id=pieza["activo_id"])


def _anotar(pieza, usuario, accion, version):
    """Entrada de actividad en el hilo de la pieza (no cuenta como comentario)."""
    _poner_comentario({
        "activo_id": pieza["activo_id"], "fecha_id": _id_ordenable(), "fecha": ahora_utc(),
        "tipo": "evento", "accion": accion, "autor": usuario["usuario"],
        "autor_nombre": usuario["nombre"], "rol": usuario["rol"],
        "texto": revision.frase(accion, version), "version": version,
    })


def _poner_comentario(item):
    aws.dynamodb().put_item(
        TableName=config.tabla("comentarios"),
        Item=aws.a_dynamo({k: v for k, v in item.items() if v is not None}))


def _sumar_abiertos(activo_id, cantidad):
    # Contador en la ficha de la pieza para enseñar "2 sin resolver" en las
    # listas sin consultar los comentarios de cada pieza.
    aws.dynamodb().update_item(
        TableName=config.tabla("activos"),
        Key={"activo_id": {"S": activo_id}},
        UpdateExpression="ADD comentarios_abiertos :n",
        ExpressionAttributeValues={":n": {"N": str(cantidad)}},
    )
