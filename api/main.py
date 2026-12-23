"""API de Ventolera Studio para el frontal en React.

Corre en AWS Lambda detrás de una URL de función (Mangum traduce el evento
de Lambda a una petición de FastAPI). Toda la lógica sigue en el paquete
ventolera/, el mismo que usa la versión de Streamlit; aquí solo están las
rutas, el login con token y la traducción de errores a códigos HTTP.

En Lambda las credenciales de AWS las da el rol de la función: no hay clave
de acceso en ningún sitio.
"""

import base64
import binascii
import logging
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from mangum import Mangum
from pydantic import BaseModel, Field

from api import tokens, vista
from ventolera import (acceso, config, costes, datos, estilos, gasto, imagenes, moderacion,
                       revision, textos)
from ventolera.permisos import MATRIZ, ROLES, PermisoDenegado, exigir, puede

registro = logging.getLogger("ventolera.api")

app = FastAPI(title="Ventolera Studio API", docs_url=None, redoc_url=None)

# Una referencia de 4 MB llega como unos 5,4 MB en base64; la URL de función
# admite 6 MB por petición.
MAX_BYTES_REFERENCIA = 4 * 1024 * 1024


# --- Errores -----------------------------------------------------------------
# Cada error del paquete ventolera se traduce a un código HTTP con un mensaje
# que el frontal puede enseñar tal cual.

def _error(codigo, mensaje):
    return JSONResponse(status_code=codigo, content={"detail": mensaje})


@app.exception_handler(PermisoDenegado)
def _permiso_denegado(request: Request, error: PermisoDenegado):
    # La API vuelve a comprobar cada permiso (R8): el frontal solo oculta botones.
    return _error(403, "Tu rol no permite hacer esto.")


@app.exception_handler(revision.ErrorRevision)
def _error_revision(request: Request, error: revision.ErrorRevision):
    return _error(422, str(error))


@app.exception_handler(moderacion.ErrorModeracion)
def _error_moderacion(request: Request, error: moderacion.ErrorModeracion):
    return _error(502, str(error))


class ContenidoBloqueado(Exception):
    """La moderación ha parado una petición (bloque 4). Ya está registrado."""


@app.exception_handler(ContenidoBloqueado)
def _contenido_bloqueado(request: Request, error: ContenidoBloqueado):
    return JSONResponse(status_code=422, content={"detail": str(error), "bloqueo": True})


def _bloquear(usuario, revision_, donde, *, coste_previo=0.0, coste_usd=0.0, **detalles):
    """Registra el bloqueo con su motivo y su coste y corta la petición."""
    datos.registrar_evento(
        usuario["usuario"], "contenido_bloqueado", donde=donde, capa=revision_.capa,
        motivo=revision_.motivo, coste_usd=coste_usd or None,
        coste_moderacion_usd=round(coste_previo + revision_.coste_usd, 6) or None,
        origen="api", **detalles)
    raise ContenidoBloqueado(moderacion.mensaje(revision_, donde))


@app.exception_handler(datos.Conflicto)
def _conflicto(request: Request, error: datos.Conflicto):
    # Bloqueo optimista (R7): otra persona se ha adelantado.
    return _error(409, "Otra persona ha cambiado esta pieza mientras tanto. "
                       "Recarga para ver la versión nueva; lo tuyo no se ha guardado.")


# --- Sesión ------------------------------------------------------------------

def usuario_actual(request: Request):
    """Usuario del token de la cabecera Authorization: Bearer <token>."""
    cabecera = request.headers.get("authorization", "")
    tipo, _, token = cabecera.partition(" ")
    if tipo.lower() != "bearer" or not token:
        raise HTTPException(status_code=401, detail="Inicia sesión para continuar.")
    try:
        return tokens.leer(token)
    except tokens.TokenInvalido:
        raise HTTPException(status_code=401, detail="La sesión ha caducado. Vuelve a entrar.")


Usuario = Depends(usuario_actual)


class Credenciales(BaseModel):
    usuario: str = Field(min_length=1, max_length=40)
    contrasena: str = Field(min_length=1, max_length=200)


@app.get("/api/salud")
def salud():
    """Comprobación rápida de que la API responde (no toca AWS)."""
    return {"estado": "ok"}


@app.post("/api/login")
def login(credenciales: Credenciales):
    usuario = credenciales.usuario.strip().lower()
    sesion = acceso.autenticar(usuario, credenciales.contrasena)
    if sesion is None:
        datos.registrar_evento(usuario, "login_fallido", origen="api")
        # Mismo mensaje si falla el usuario o la contraseña, para no dar pistas.
        raise HTTPException(status_code=401, detail="Usuario o contraseña incorrectos.")
    datos.registrar_evento(sesion["usuario"], "login_ok", origen="api")
    return {"token": tokens.crear(sesion), "usuario": sesion}


@app.post("/api/logout")
def logout(usuario=Usuario):
    # El token caduca solo; esto deja constancia en el registro, como Streamlit.
    datos.registrar_evento(usuario["usuario"], "logout", origen="api")
    return {"ok": True}


@app.get("/api/yo")
def yo(usuario=Usuario):
    return {"usuario": usuario}


# --- Datos fijos para los formularios -----------------------------------------

@app.get("/api/config")
def configuracion(usuario=Usuario):
    """Opciones de los formularios y permisos del rol, para no repetirlos en React."""
    rango = costes.rango_coste_texto(config.modelo_texto)
    return {
        "simulado": config.SIMULAR_BEDROCK,
        "roles": ROLES,
        "permisos": sorted(a for a, roles in MATRIZ.items() if usuario["rol"] in roles),
        "imagen": {
            "estilos": {k: v["nombre"] for k, v in estilos.ESTILOS.items()},
            "estilo_defecto": estilos.ESTILO_DEFECTO,
            "negativo_base": estilos.NEGATIVO_BASE,
            "aspectos": imagenes.ASPECTOS,
            "modelos": {k: {c: v[c] for c in ("nombre", "corto", "descripcion",
                                                "precio_imagen", "necesita_referencia")}
                        for k, v in costes.MODELOS_IMAGEN.items()},
            "max_caracteres": imagenes.MAX_CARACTERES,
            "semilla_max": imagenes.SEMILLA_MAX,
            "fidelidad_defecto": imagenes.FIDELIDAD_DEFECTO,
            "max_bytes_referencia": MAX_BYTES_REFERENCIA,
            "limite_dia": config.LIMITE_IMAGENES_DIA,
        },
        "texto": {
            "operaciones": {k: {"nombre": v["nombre"], "ayuda": v["ayuda"]}
                            for k, v in textos.OPERACIONES.items()},
            "enfoques": textos.ENFOQUES,
            "max_caracteres": textos.MAX_CARACTERES,
            "modelo": costes.nombre_modelo_texto(config.MODELO_TEXTO),
            "modelo_corregir": costes.nombre_modelo_texto(config.MODELO_CORREGIR),
            "coste_min": rango[0] if rango else None,
            "coste_max": rango[1] if rango else None,
        },
        "revision": {
            "max_comentario": revision.MAX_COMENTARIO,
            "max_encargo": revision.MAX_BRIEFING,
            "ayuda_encargo": revision.AYUDA_ENCARGO,
            "acciones": {k: v["nombre"] for k, v in revision.ACCIONES.items()},
        },
        "fecha_precios": costes.FECHA_PRECIOS,
    }


# --- Inicio, Tablero, Galería y listas -------------------------------------------

def _cuota(usuario):
    usadas = datos.imagenes_generadas_hoy(usuario["usuario"])
    return {"usadas": usadas, "limite": config.LIMITE_IMAGENES_DIA,
            "quedan": max(config.LIMITE_IMAGENES_DIA - usadas, 0)}


def _piezas(usuario):
    visibles = [p for p in datos.listar_piezas() if vista.visible(p, usuario)]
    datos.completar_miniaturas(visibles)
    return [vista.pieza(p, usuario) for p in visibles]


@app.get("/api/piezas")
def piezas(usuario=Usuario):
    """Imágenes y textos que puede ver el usuario, de la más reciente a la más antigua."""
    return {"piezas": _piezas(usuario)}


@app.get("/api/inicio")
def inicio(usuario=Usuario):
    respuesta = {"piezas": _piezas(usuario)}
    if puede(usuario["rol"], "generar_imagen"):
        respuesta["cuota"] = _cuota(usuario)
    if puede(usuario["rol"], "ver_costes"):
        # Registro de auditoría y gasto del día (R9, R13).
        eventos = datos.eventos_del_dia()
        respuesta["gasto_hoy"] = datos.gasto_del_dia(eventos)
        respuesta["actividad"] = sorted(eventos, key=lambda e: e["fecha_id"], reverse=True)
        respuesta["nombres"] = datos.nombres_usuarios()
    return respuesta


@app.get("/api/costes")
def costes_del_mes(mes: str = "", usuario=Usuario):
    """Gasto en IA de un mes (AAAA-MM; por defecto, el actual) para el panel de costes (R13)."""
    exigir(usuario, "ver_costes")
    hoy = datos.hoy()
    mes = mes or hoy[:7]
    try:
        dias = gasto.dias_del_mes(mes, hoy)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    # Una consulta por día: los eventos están agrupados por día en DynamoDB.
    eventos = [e for dia in dias for e in datos.eventos_del_dia(dia)]
    return {"mes": mes, "mes_actual": hoy[:7], "fecha_precios": costes.FECHA_PRECIOS,
            "nombres": datos.nombres_usuarios(), **gasto.resumir(eventos, dias)}


def _cargar(activo_id, usuario):
    p = datos.obtener_activo(activo_id)
    if p is None or not vista.visible(p, usuario):
        raise HTTPException(status_code=404, detail="Esta pieza no existe.")
    return p


@app.get("/api/piezas/{activo_id}")
def ficha(activo_id: str, usuario=Usuario):
    """Una pieza con sus comentarios, su actividad y, si es un texto, sus versiones."""
    p = _cargar(activo_id, usuario)
    respuesta = {
        "pieza": vista.pieza(p, usuario),
        "comentarios": [vista.comentario(c, p, usuario)
                        for c in datos.listar_comentarios(activo_id)],
    }
    # Imagen rehecha: el aprobador ve la anterior y lo que pidió (I49).
    anterior = datos.obtener_activo(p["sustituye_a"]) if p.get("sustituye_a") else None
    if anterior:
        respuesta["anterior"] = {
            "pieza": vista.pieza(anterior, usuario),
            "comentarios": datos.listar_comentarios(anterior["activo_id"])}
    if p["tipo"] == "texto":
        versiones = datos.listar_versiones(activo_id)
        for v in versiones:
            v["etiqueta"] = textos.etiqueta_origen(v)
        respuesta["versiones"] = versiones
        # Antes de enviar, los mismos controles de R5 contra el texto inicial.
        inicial = versiones[-1]["texto"] if versiones else p["texto_actual"]
        respuesta["avisos"] = textos.revisar(inicial, p["texto_actual"], "manual", _marcas(p))
    return respuesta


@app.get("/api/textos/{activo_id}/comparar")
def comparar(activo_id: str, antes: int, despues: int, usuario=Usuario):
    """Comparación palabra a palabra de dos versiones (R6)."""
    _texto(activo_id, usuario)
    texto_de = {v["version"]: v["texto"] for v in datos.listar_versiones(activo_id)}
    if antes not in texto_de or despues not in texto_de:
        raise HTTPException(status_code=404, detail="Esa versión no existe.")
    quitadas, anadidas = textos.resumen_cambios(texto_de[antes], texto_de[despues])
    return {"trozos": textos.comparar_trozos(texto_de[antes], texto_de[despues]),
            "cambios": {"quitadas": quitadas, "anadidas": anadidas}}


@app.get("/api/piezas/{activo_id}/descarga")
def descarga(activo_id: str, usuario=Usuario):
    """Descarga para publicar: solo si una persona la ha aprobado (R11)."""
    p = _cargar(activo_id, usuario)
    if not revision.puede_descargar_para_publicar(p, usuario):
        raise HTTPException(status_code=403,
                            detail="Solo se descarga para publicar lo que está aprobado.")
    datos.registrar_evento(usuario["usuario"], "descarga", activo_id=activo_id)
    if p["tipo"] == "imagen":
        nombre = f"ventolera_{activo_id[:8]}.png"
        return {"url": datos.url_firmada(p["s3_key"], nombre), "nombre": nombre}
    return {"texto": p["texto_actual"],
            "nombre": f"ventolera_{activo_id[:8]}_v{p['version_actual']}.txt"}


# --- Generar imagen (bloque 1) ---------------------------------------------------

class PeticionImagen(BaseModel):
    descripcion: str = Field(max_length=imagenes.MAX_CARACTERES)
    estilo: str = estilos.ESTILO_DEFECTO
    aspecto: str = "1:1"
    semilla: int = Field(default=0, ge=0, le=imagenes.SEMILLA_MAX)
    negativo: str = Field(default="", max_length=500)
    referencia: str | None = None   # imagen en base64, solo con Style Guide
    fidelidad: float = Field(default=imagenes.FIDELIDAD_DEFECTO, ge=0, le=1)
    cliente: str = Field(default="", max_length=60)
    encargo: str = Field(default="", max_length=revision.MAX_BRIEFING)
    # Bloque 4 (I45, D33): si la descripción habla de personas, pedir variedad
    # de perfiles. En una foto de producto no se añade (I48).
    diversidad: bool = True
    # Imagen con cambios pedidos que se rehace (I49).
    sustituye_a: str = Field(default="", max_length=64)


@app.get("/api/imagenes/cuota")
def cuota(usuario=Usuario):
    exigir(usuario, "generar_imagen")
    return _cuota(usuario)


@app.post("/api/imagenes")
def generar_imagen(peticion: PeticionImagen, usuario=Usuario):
    """Genera la imagen con Stability, la marca como IA, la sube a S3 y la registra."""
    exigir(usuario, "generar_imagen")
    if not config.SIMULAR_BEDROCK and _cuota(usuario)["quedan"] == 0:
        datos.registrar_evento(usuario["usuario"], "limite_alcanzado")
        raise HTTPException(status_code=429, detail="Has llegado al límite de imágenes de hoy.")

    referencia = None
    if peticion.referencia:
        try:
            crudo = base64.b64decode(peticion.referencia, validate=True)
        except (binascii.Error, ValueError):
            raise HTTPException(status_code=400, detail="La imagen de referencia no es válida.")
        if len(crudo) > MAX_BYTES_REFERENCIA:
            raise HTTPException(status_code=400,
                                detail="La imagen de referencia no puede pasar de 4 MB.")
        try:
            referencia = imagenes.preparar_referencia(crudo)
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error))

    modelo = next(k for k, v in costes.MODELOS_IMAGEN.items()
                  if v["necesita_referencia"] == bool(referencia))

    # Bloque 4: filtro propio y guardrail sobre la descripción antes de pagar la imagen.
    resumen = peticion.descripcion[:300]
    propio = moderacion.filtro_propio(peticion.descripcion, peticion.cliente)
    if propio.bloqueado:
        _bloquear(usuario, propio, "descripcion", descripcion=resumen)
    # El prompt negativo no se revisa: dice lo que NO se quiere ("sin sangre") y
    # daría falsos positivos.
    entrada = moderacion.revisar_texto(peticion.descripcion, "INPUT")
    if entrada.bloqueado:
        _bloquear(usuario, entrada, "descripcion", descripcion=resumen)
    if referencia:
        ref = moderacion.revisar_imagen(crudo, "INPUT")
        entrada.coste_usd += ref.coste_usd
        if ref.bloqueado:
            _bloquear(usuario, ref, "referencia", coste_previo=entrada.coste_usd - ref.coste_usd,
                      descripcion=resumen)
    diversidad = peticion.diversidad
    if diversidad and not estilos.menciona_personas(peticion.descripcion):
        diversidad = None   # marcada, pero no hace falta
    try:
        cuerpo = imagenes.construir_peticion(
            peticion.descripcion, peticion.estilo, peticion.aspecto, peticion.semilla,
            peticion.negativo, modelo=modelo, referencia=referencia,
            fidelidad=peticion.fidelidad, diversidad=bool(diversidad))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    nombre_modelo = costes.MODELOS_IMAGEN[modelo]["nombre"]
    try:
        resultado = imagenes.generar(cuerpo, modelo)
    except imagenes.ImagenFiltrada as error:
        datos.registrar_evento(usuario["usuario"], "imagen_filtrada", modelo=modelo,
                               motivo=str(error), descripcion=peticion.descripcion[:300])
        # El filtro de Stability a veces bloquea descripciones inofensivas (I15).
        raise HTTPException(status_code=422, detail=(
            "El filtro de seguridad del modelo ha bloqueado esta imagen y no cuenta para tu "
            "límite diario. A veces bloquea descripciones inofensivas: prueba con otra "
            "semilla o cambiando alguna palabra. Queda registrado."))
    except imagenes.ErrorGeneracion as error:
        datos.registrar_evento(usuario["usuario"], "error_bedrock", modelo=modelo,
                               motivo=str(error))
        raise HTTPException(status_code=502, detail=str(error))

    # La imagen ya está pagada; si el guardrail la rechaza, no se guarda ni cuenta
    # para el límite diario, pero su coste queda en el registro.
    salida = moderacion.revisar_imagen(resultado.png)
    if salida.bloqueado:
        _bloquear(usuario, salida, "imagen", coste_previo=entrada.coste_usd,
                  coste_usd=resultado.coste_usd, modelo=modelo, descripcion=resumen)

    # Si la anterior ya no está o no es suya, la imagen se guarda sin enlazarla:
    # ya está pagada y no es motivo para perderla.
    anterior = datos.obtener_activo(peticion.sustituye_a) if peticion.sustituye_a else None
    enlazar = bool(anterior) and revision.puede_sustituir(anterior, usuario)
    if resultado.model_id == costes.MODELO_SIMULADO:
        nombre_modelo = "imagen simulada"
    resultado.png = imagenes.marcar_como_ia(resultado.png, nombre_modelo)
    activo = datos.guardar_imagen(
        usuario, resultado, descripcion=peticion.descripcion, estilo=peticion.estilo,
        aspecto=peticion.aspecto, modelo_nombre=nombre_modelo,
        semilla_aleatoria=peticion.semilla == 0, cliente=peticion.cliente,
        briefing=peticion.encargo, diversidad=diversidad,
        sustituye_a=peticion.sustituye_a if enlazar else "",
        coste_moderacion_usd=round(entrada.coste_usd + salida.coste_usd, 6))
    return {"pieza": vista.pieza(activo, usuario), "cuota": _cuota(usuario)}


# --- Textos y Claude (bloque 2) ------------------------------------------------

class NuevoTexto(BaseModel):
    titulo: str = Field(min_length=1, max_length=80)
    cliente: str = Field(min_length=1, max_length=60)
    texto: str = Field(min_length=1, max_length=textos.MAX_CARACTERES)
    marcas: list[str] = Field(default=[], max_length=20)
    encargo: str = Field(default="", max_length=revision.MAX_BRIEFING)


class PeticionClaude(BaseModel):
    texto: str = Field(min_length=1, max_length=textos.MAX_CARACTERES)
    operacion: str
    tono: str = Field(default="", max_length=200)
    base_version: int


class VersionManual(BaseModel):
    texto: str = Field(min_length=1, max_length=textos.MAX_CARACTERES)
    base_version: int


class AceptarPropuesta(BaseModel):
    propuesta: str   # token que devolvió /claude


class Revertir(BaseModel):
    numero: int
    base_version: int


class Descartar(BaseModel):
    operacion: str


class AjustesTexto(BaseModel):
    tono: str = Field(default="", max_length=200)
    marcas: list[Annotated[str, Field(max_length=60)]] = Field(default=[], max_length=20)


def _marcas(p):
    # Las marcas del texto y el cliente: si una propuesta los pierde, se avisa (R5).
    return p.get("marcas", []) + ([p["cliente"]] if p.get("cliente") else [])


def _texto(activo_id, usuario):
    p = _cargar(activo_id, usuario)
    if p["tipo"] != "texto":
        raise HTTPException(status_code=404, detail="Esta pieza no es un texto.")
    return p


@app.post("/api/textos")
def crear_texto(nuevo: NuevoTexto, usuario=Usuario):
    activo = datos.crear_texto(usuario, nuevo.titulo, nuevo.cliente, nuevo.texto,
                               nuevo.marcas, nuevo.encargo)
    return {"pieza": vista.pieza(activo, usuario)}


@app.put("/api/textos/{activo_id}/ajustes")
def guardar_ajustes(activo_id: str, cuerpo: AjustesTexto, usuario=Usuario):
    """Tono de marca y nombres protegidos del texto, para todas sus propuestas (I49)."""
    p = _texto(activo_id, usuario)
    datos.guardar_ajustes_texto(usuario, p, cuerpo.tono, cuerpo.marcas)
    return {"pieza": vista.pieza(datos.obtener_activo(activo_id), usuario)}


@app.post("/api/textos/{activo_id}/claude")
def mejorar_con_claude(activo_id: str, peticion: PeticionClaude, usuario=Usuario):
    """Pide una propuesta a Claude sobre lo que hay en el editor. No guarda nada."""
    exigir(usuario, "editar_texto")
    p = _texto(activo_id, usuario)
    if peticion.operacion not in textos.OPERACIONES:
        raise HTTPException(status_code=400, detail="Operación desconocida.")
    # Bloque 4: el guardrail revisa lo que se manda a Claude (y el tono pedido).
    entrada = moderacion.revisar_texto(f"{peticion.texto}\n{peticion.tono}".strip(), "INPUT")
    if entrada.bloqueado:
        _bloquear(usuario, entrada, "texto", activo_id=activo_id,
                  operacion=peticion.operacion)
    try:
        propuesta = textos.editar(peticion.texto, peticion.operacion, peticion.tono,
                                  _marcas(p))
    except (textos.ErrorEdicion, ValueError) as error:
        raise HTTPException(status_code=502, detail=str(error))
    # ...y lo que devuelve Claude, antes de enseñarlo.
    salida = moderacion.revisar_texto("\n\n".join(propuesta.textos), "OUTPUT")
    if salida.bloqueado:
        _bloquear(usuario, salida, "propuesta", coste_previo=entrada.coste_usd,
                  coste_usd=propuesta.coste_usd, activo_id=activo_id,
                  operacion=peticion.operacion, modelo=propuesta.model_id)
    # Bedrock cobra la propuesta aunque luego se descarte: la apunto ya (R13).
    datos.registrar_evento(
        usuario["usuario"], "edicion_propuesta", activo_id=activo_id,
        operacion=peticion.operacion, modelo=propuesta.model_id, esfuerzo=propuesta.esfuerzo,
        tokens_entrada=propuesta.tokens_entrada, tokens_salida=propuesta.tokens_salida,
        coste_usd=propuesta.coste_usd, segundos=propuesta.segundos, origen="api",
        coste_moderacion_usd=round(entrada.coste_usd + salida.coste_usd, 6) or None)

    variaciones = peticion.operacion == "variaciones"
    opciones = []
    for i, texto_nuevo in enumerate(propuesta.textos):
        enfoque = textos.ENFOQUES[i] if variaciones and i < 3 else None
        version = {
            "activo_id": activo_id, "base_version": peticion.base_version,
            "texto": texto_nuevo, "origen": peticion.operacion, "enfoque": enfoque,
            "tono": peticion.tono.strip(), "modelo": propuesta.model_id,
            "esfuerzo": propuesta.esfuerzo, "tokens_entrada": propuesta.tokens_entrada,
            "tokens_salida": propuesta.tokens_salida, "coste_usd": propuesta.coste_usd,
            "segundos": propuesta.segundos,
        }
        quitadas, anadidas = textos.resumen_cambios(peticion.texto, texto_nuevo)
        opciones.append({
            "texto": texto_nuevo,
            "enfoque": enfoque,
            "avisos": propuesta.avisos[i],
            "cambios": {"quitadas": quitadas, "anadidas": anadidas},
            "trozos": textos.comparar_trozos(peticion.texto, texto_nuevo),
            "token": tokens.firmar_propuesta(version),
        })
    return {
        "operacion": peticion.operacion,
        "modelo": costes.nombre_modelo_texto(propuesta.model_id),
        "coste_usd": propuesta.coste_usd,
        "segundos": propuesta.segundos,
        "opciones": opciones,
    }


def _guardar(usuario, activo_id, version):
    try:
        guardada = datos.guardar_version(usuario, activo_id, version)
    except datos.Conflicto:
        datos.registrar_evento(usuario["usuario"], "conflicto", activo_id=activo_id,
                               version=version["version"])
        raise
    p = datos.obtener_activo(activo_id)
    return {"version": guardada, "pieza": vista.pieza(p, usuario)}


@app.post("/api/textos/{activo_id}/versiones")
def guardar_manual(activo_id: str, cuerpo: VersionManual, usuario=Usuario):
    """Guarda lo escrito en el editor como versión nueva (R6). Conflicto = 409 (R7)."""
    _texto(activo_id, usuario)
    version = textos.nueva_version(cuerpo.base_version, cuerpo.texto, "manual", usuario)
    return _guardar(usuario, activo_id, version)


@app.post("/api/textos/{activo_id}/aceptar")
def aceptar_propuesta(activo_id: str, cuerpo: AceptarPropuesta, usuario=Usuario):
    """Guarda una propuesta de Claude tal como la devolvió /claude."""
    try:
        propuesta = tokens.leer_propuesta(cuerpo.propuesta)
    except tokens.TokenInvalido:
        raise HTTPException(status_code=400, detail=(
            "La propuesta ha caducado. Pide otra a Claude."))
    if propuesta.pop("activo_id") != activo_id:
        raise HTTPException(status_code=400, detail="La propuesta es de otro texto.")
    _texto(activo_id, usuario)
    base, texto_nuevo, origen = (propuesta.pop("base_version"), propuesta.pop("texto"),
                                 propuesta.pop("origen"))
    version = textos.nueva_version(base, texto_nuevo, origen, usuario, **propuesta)
    return _guardar(usuario, activo_id, version)


@app.post("/api/textos/{activo_id}/descartar")
def descartar(activo_id: str, cuerpo: Descartar, usuario=Usuario):
    _texto(activo_id, usuario)
    datos.registrar_evento(usuario["usuario"], "edicion_descartada", activo_id=activo_id,
                           operacion=cuerpo.operacion[:20])
    return {"ok": True}


@app.post("/api/textos/{activo_id}/revertir")
def revertir(activo_id: str, cuerpo: Revertir, usuario=Usuario):
    """Crea una versión nueva con el texto de una antigua. No borra nada (R6)."""
    _texto(activo_id, usuario)
    try:
        version = textos.revertir(datos.listar_versiones(activo_id), cuerpo.numero,
                                  cuerpo.base_version, usuario)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    return _guardar(usuario, activo_id, version)


# --- Revisión, comentarios y encargo (bloque 3) ------------------------------------

class CambioEstado(BaseModel):
    accion: str
    comentario: str = Field(default="", max_length=revision.MAX_COMENTARIO)
    # Lo que el usuario tenía delante al pulsar: si la pieza ha cambiado desde
    # entonces, DynamoDB rechaza la escritura y la API responde 409 (R7).
    estado: str
    version: int | None = None


class NuevoComentario(BaseModel):
    texto: str = Field(min_length=1, max_length=revision.MAX_COMENTARIO)


class Resolver(BaseModel):
    fecha_id: str
    resuelto: bool = True


class Encargo(BaseModel):
    encargo: str = Field(default="", max_length=revision.MAX_BRIEFING)
    cliente: str | None = Field(default=None, max_length=60)


def _moderar_envio(usuario, p, vista_usuario):
    """Pasa un texto por el guardrail antes de enviarlo a revisión (I56).

    Lo escrito a mano no pasa por Claude, así que este es su único filtro
    automático. Devuelve el coste para guardarlo con el cambio de estado.
    """
    # Primero las reglas y la versión: si no se puede enviar, no se paga la revisión.
    revision.comprobar(vista_usuario, usuario, "enviar")
    if (vista_usuario["estado"], vista_usuario["version_actual"]) != (
            p["estado"], p["version_actual"]):
        raise datos.Conflicto("La pieza ha cambiado mientras la mirabas.")
    resultado = moderacion.revisar_texto(p["texto_actual"], "INPUT")
    if resultado.bloqueado:
        _bloquear(usuario, resultado, "revision", activo_id=p["activo_id"],
                  version=p["version_actual"])
    return resultado.coste_usd or None


@app.post("/api/piezas/{activo_id}/estado")
def cambiar_estado(activo_id: str, cambio: CambioEstado, usuario=Usuario):
    p = _cargar(activo_id, usuario)
    vista_usuario = {**p, "estado": cambio.estado}
    if p["tipo"] == "texto":
        vista_usuario["version_actual"] = cambio.version
    coste = None
    if p["tipo"] == "texto" and cambio.accion == "enviar":
        coste = _moderar_envio(usuario, p, vista_usuario)
    datos.cambiar_estado(usuario, vista_usuario, cambio.accion, cambio.comentario,
                         coste_moderacion_usd=coste)
    return {"pieza": vista.pieza(datos.obtener_activo(activo_id), usuario)}


class Borrado(BaseModel):
    # Lo que el usuario tenía delante, como en CambioEstado (R7).
    estado: str
    version: int | None = None


@app.post("/api/piezas/{activo_id}/borrar")
def borrar(activo_id: str, cuerpo: Borrado, usuario=Usuario):
    """Borra una pieza en borrador o con cambios pedidos (I35)."""
    p = _cargar(activo_id, usuario)
    if cuerpo.estado != p["estado"] or cuerpo.version != p.get("version_actual"):
        raise datos.Conflicto("La pieza ha cambiado mientras la mirabas.")
    datos.borrar_pieza(usuario, p)
    return {"ok": True}


@app.post("/api/piezas/{activo_id}/comentarios")
def comentar(activo_id: str, cuerpo: NuevoComentario, usuario=Usuario):
    p = _cargar(activo_id, usuario)
    c = datos.comentar(usuario, p, cuerpo.texto, p.get("version_actual"))
    return {"comentario": vista.comentario(c, p, usuario)}


@app.post("/api/piezas/{activo_id}/comentarios/resolver")
def resolver(activo_id: str, cuerpo: Resolver, usuario=Usuario):
    p = _cargar(activo_id, usuario)
    c = next((c for c in datos.listar_comentarios(activo_id)
              if c["fecha_id"] == cuerpo.fecha_id and c.get("tipo") == "comentario"), None)
    if c is None:
        raise HTTPException(status_code=404, detail="Ese comentario no existe.")
    datos.resolver_comentario(usuario, p, c, cuerpo.resuelto)
    return {"ok": True}


@app.put("/api/piezas/{activo_id}/encargo")
def guardar_encargo(activo_id: str, cuerpo: Encargo, usuario=Usuario):
    p = _cargar(activo_id, usuario)
    datos.guardar_briefing(usuario, p, cuerpo.encargo, cuerpo.cliente)
    return {"pieza": vista.pieza(datos.obtener_activo(activo_id), usuario)}


# Punto de entrada de Lambda. lifespan="off" porque la app no tiene tareas de
# arranque ni de cierre.
handler = Mangum(app, lifespan="off")
