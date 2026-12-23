"""API para el frontal en React: login con token y permisos (R8, R10).

No llama a AWS: sustituyo la búsqueda del usuario y el registro de eventos
por funciones de prueba, porque lo que se prueba aquí es la capa HTTP.
"""

import pytest
from fastapi.testclient import TestClient

from api import main, tokens

REDACTORA = {"usuario": "redactor", "nombre": "Lucía", "rol": "redactor"}


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setenv("VENTOLERA_JWT_SECRETO", "x" * 64)
    eventos = []
    monkeypatch.setattr(main.datos, "registrar_evento", lambda u, t, **d: eventos.append((u, t)))
    monkeypatch.setattr(
        main.acceso,
        "autenticar",
        lambda u, c: dict(REDACTORA) if (u, c) == ("redactor", "buena") else None,
    )
    c = TestClient(main.app)
    c.eventos = eventos
    return c


def test_salud(cliente):
    assert cliente.get("/api/salud").json() == {"estado": "ok"}


def test_login_correcto_da_un_token_que_sirve(cliente):
    r = cliente.post("/api/login", json={"usuario": " Redactor ", "contrasena": "buena"})
    assert r.status_code == 200
    token = r.json()["token"]
    yo = cliente.get("/api/yo", headers={"Authorization": f"Bearer {token}"})
    assert yo.json()["usuario"] == REDACTORA
    assert cliente.eventos == [("redactor", "login_ok")]


def test_login_fallido_no_dice_que_fallo(cliente):
    r = cliente.post("/api/login", json={"usuario": "redactor", "contrasena": "mala"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Usuario o contraseña incorrectos."
    assert "token" not in r.json()
    assert cliente.eventos == [("redactor", "login_fallido")]


@pytest.mark.parametrize("cabecera", [None, "Bearer", "Basic abc", "Bearer no-es-un-token"])
def test_sin_token_valido_no_entra(cliente, cabecera):
    headers = {"Authorization": cabecera} if cabecera else {}
    assert cliente.get("/api/yo", headers=headers).status_code == 401


def test_token_caducado_o_de_otra_clave(cliente, monkeypatch):
    monkeypatch.setattr(tokens, "DURACION", tokens.timedelta(seconds=-1))
    caducado = tokens.crear(REDACTORA)
    with pytest.raises(tokens.TokenInvalido):
        tokens.leer(caducado)
    monkeypatch.setattr(tokens, "DURACION", tokens.timedelta(hours=8))
    ajeno = tokens.jwt.encode({"sub": "admin", "nombre": "x", "rol": "administrador",
                               "exp": 9999999999}, "otra-clave" * 8, algorithm="HS256")
    assert cliente.get("/api/yo", headers={"Authorization": f"Bearer {ajeno}"}).status_code == 401


def test_sin_secreto_no_firma(monkeypatch):
    monkeypatch.setenv("VENTOLERA_JWT_SECRETO", "corta")
    with pytest.raises(RuntimeError):
        tokens.crear(REDACTORA)


def test_permiso_denegado_es_403():
    from ventolera.permisos import PermisoDenegado

    respuesta = main._permiso_denegado(None, PermisoDenegado("no"))
    assert respuesta.status_code == 403


# --- Rutas de piezas, imágenes, textos y revisión ---------------------------------
# Sustituyo las funciones de datos que tocan DynamoDB y S3 por un almacén en
# memoria muy simple. Lo que se prueba es que la API aplica las reglas de
# revision.py y permisos.py y traduce bien los errores.

def _token(c, usuario):
    return {"Authorization": f"Bearer {tokens.crear(usuario)}"}


DISENADORA = {"usuario": "disenador", "nombre": "Marta", "rol": "disenador"}
APROBADOR = {"usuario": "aprobador", "nombre": "Pablo", "rol": "aprobador"}


@pytest.fixture
def almacen(cliente, monkeypatch):
    piezas = {
        "t1": {"activo_id": "t1", "tipo": "texto", "titulo": "Post", "autor": "redactor",
               "autor_nombre": "Lucía", "fecha": "2026-12-20", "estado": "borrador",
               "version_actual": 1, "texto_actual": "Hola", "cliente": "Brisa",
               "briefing": "Verano", "marcas": []},
        "i1": {"activo_id": "i1", "tipo": "imagen", "titulo": "Botella", "autor": "disenador",
               "autor_nombre": "Marta", "fecha": "2026-12-20", "estado": "aprobado",
               "aspecto": "4:5", "s3_key": "imagenes/i1.png", "cliente": "Brisa", "briefing": "x"},
    }
    monkeypatch.setattr(main.datos, "listar_piezas", lambda: list(piezas.values()))
    monkeypatch.setattr(main.datos, "obtener_activo", lambda i: piezas.get(i))
    monkeypatch.setattr(main.datos, "url_firmada", lambda k, n=None, **_: f"https://s3/{k}?{n}")
    monkeypatch.setattr(main.datos, "completar_miniaturas", lambda piezas: None)
    monkeypatch.setattr(main.datos, "imagenes_generadas_hoy", lambda u: 10)
    return piezas


def test_piezas_llevan_lo_que_puede_hacer_cada_rol(cliente, almacen):
    r = cliente.get("/api/piezas", headers=_token(cliente, REDACTORA)).json()["piezas"]
    texto = next(p for p in r if p["activo_id"] == "t1")
    imagen = next(p for p in r if p["activo_id"] == "i1")
    assert texto["acciones"] == ["enviar"] and texto["me_toca"]
    assert imagen["url"].startswith("https://s3/") and "s3_key" not in imagen
    assert imagen["miniatura"] == imagen["url"]  # sin copia pequeña, la grande (I50)
    assert imagen["puede_descargar"]  # aprobada (R11)
    r = cliente.get("/api/piezas", headers=_token(cliente, APROBADOR)).json()["piezas"]
    assert next(p for p in r if p["activo_id"] == "t1")["acciones"] == []


def test_redactor_no_genera_imagenes(cliente, almacen):
    r = cliente.post("/api/imagenes", json={"descripcion": "una botella"},
                     headers=_token(cliente, REDACTORA))
    assert r.status_code == 403


def test_limite_diario_429(cliente, almacen, monkeypatch):
    monkeypatch.setattr(main.config, "SIMULAR_BEDROCK", False)
    r = cliente.post("/api/imagenes", json={"descripcion": "una botella"},
                     headers=_token(cliente, DISENADORA))
    assert r.status_code == 429
    assert cliente.eventos[-1] == ("disenador", "limite_alcanzado")


def test_descarga_solo_si_aprobada_y_queda_en_la_actividad(cliente, almacen, monkeypatch):
    hilo = []
    monkeypatch.setattr(main.datos, "_poner_comentario", hilo.append)
    cabecera = _token(cliente, REDACTORA)
    assert cliente.get("/api/piezas/t1/descarga", headers=cabecera).status_code == 403
    assert not hilo
    r = cliente.get("/api/piezas/i1/descarga", headers=cabecera).json()
    assert r["nombre"] == "brisa_botella_4-5.png" and r["nombre"] in r["url"]
    # Se ve en la ficha quién la ha descargado (I59).
    assert hilo[0]["autor"] == "redactor" and hilo[0]["texto"] == "descargó la imagen para publicar"
    assert cliente.eventos[-1] == ("redactor", "descarga")


@pytest.mark.parametrize("pieza, nombre", [
    ({"tipo": "texto", "cliente": "Horchatería Ñu & Cía.", "titulo": "Post: ¡verano!", "version_actual": 3},
     "horchateria-nu-cia_post-verano_v3.txt"),
    ({"tipo": "imagen", "cliente": "", "titulo": "Botella de horchata artesanal sobre una mesa de madera…",
      "aspecto": "1:1"}, "botella-de-horchata-artesanal-sobre-una_1-1.png"),
    ({"tipo": "imagen", "cliente": None, "titulo": "¿?", "aspecto": "16:9"}, "16-9.png"),
])
def test_nombre_del_archivo_descargado(pieza, nombre):
    assert main.datos.nombre_archivo(pieza) == nombre


def test_cambio_de_estado_usa_lo_que_vio_el_usuario(cliente, almacen, monkeypatch):
    vistos = []

    def cambiar(usuario, pieza, accion, comentario="", **_):
        vistos.append((pieza["estado"], pieza["version_actual"], accion))
        raise main.datos.Conflicto("cambió")

    monkeypatch.setattr(main.datos, "cambiar_estado", cambiar)
    r = cliente.post("/api/piezas/t1/estado", headers=_token(cliente, REDACTORA),
                     json={"accion": "enviar", "estado": "borrador", "version": 1})
    assert r.status_code == 409  # R7
    assert vistos == [("borrador", 1, "enviar")]


def test_pedir_cambios_sin_comentario_es_422(cliente, almacen):
    almacen["t1"]["estado"] = "en_revision"
    r = cliente.post("/api/piezas/t1/estado", headers=_token(cliente, APROBADOR),
                     json={"accion": "pedir_cambios", "estado": "en_revision", "version": 1})
    assert r.status_code == 422
    assert "explicar" in r.json()["detail"]


def test_propuesta_de_claude_firmada_y_aceptada(cliente, almacen, monkeypatch):
    monkeypatch.setattr(main.config, "SIMULAR_BEDROCK", True)
    monkeypatch.setattr(main.textos.config, "SIMULAR_BEDROCK", True)
    guardadas = []
    monkeypatch.setattr(main.datos, "guardar_version",
                        lambda u, a, v: guardadas.append(v) or v)
    cabecera = _token(cliente, REDACTORA)
    r = cliente.post("/api/textos/t1/claude", headers=cabecera, json={
        "texto": "tambien vendemos horchata", "operacion": "corregir", "base_version": 1})
    assert r.status_code == 200
    opcion = r.json()["opciones"][0]
    assert {t[0] for t in opcion["trozos"]} >= {"igual"}
    assert cliente.eventos[-1] == ("redactor", "edicion_propuesta")

    r = cliente.post("/api/textos/t1/aceptar", headers=cabecera,
                     json={"propuesta": opcion["token"]})
    assert r.status_code == 200
    assert guardadas[0]["version"] == 2 and guardadas[0]["origen"] == "corregir"
    assert guardadas[0]["texto"] == opcion["texto"].strip()

    # Una propuesta manipulada o de otro texto no se acepta.
    roto = opcion["token"][:-3] + ("aaa" if not opcion["token"].endswith("aaa") else "bbb")
    assert cliente.post("/api/textos/t1/aceptar", headers=cabecera,
                        json={"propuesta": roto}).status_code == 400
    almacen["t2"] = {**almacen["t1"], "activo_id": "t2"}
    assert cliente.post("/api/textos/t2/aceptar", headers=cabecera,
                        json={"propuesta": opcion["token"]}).status_code == 400


def test_un_token_de_propuesta_no_sirve_de_sesion(cliente):
    falso = tokens.firmar_propuesta({"sub": "admin", "nombre": "x", "rol": "administrador"})
    assert cliente.get("/api/yo", headers={"Authorization": f"Bearer {falso}"}).status_code == 401


def test_comparar_versiones(cliente, almacen, monkeypatch):
    monkeypatch.setattr(main.datos, "listar_versiones", lambda a: [
        {"version": 2, "texto": "vendemos horchata fresca"},
        {"version": 1, "texto": "vendemos horchata"}])
    cabecera = _token(cliente, REDACTORA)
    r = cliente.get("/api/textos/t1/comparar?antes=1&despues=2", headers=cabecera)
    assert r.status_code == 200
    assert r.json()["cambios"] == {"quitadas": 0, "anadidas": 1}
    assert ["anadido", "fresca"] in [[t, x.strip()] for t, x in r.json()["trozos"]]
    assert cliente.get("/api/textos/t1/comparar?antes=1&despues=9",
                       headers=cabecera).status_code == 404


def test_borrar_solo_borradores_propios_y_lo_que_vio(cliente, almacen, monkeypatch):
    borradas = []
    monkeypatch.setattr(main.datos, "borrar_pieza",
                        lambda u, p: main.revision.comprobar_borrar(p, u) or borradas.append(p["activo_id"]))
    cab = _token(cliente, REDACTORA)
    # Lo que vio no coincide con lo que hay: conflicto (R7).
    assert cliente.post("/api/piezas/t1/borrar", headers=cab,
                        json={"estado": "en_revision", "version": 1}).status_code == 409
    # Una imagen aprobada no se borra, ni siquiera viéndola tal cual.
    assert cliente.post("/api/piezas/i1/borrar", headers=cab,
                        json={"estado": "aprobado"}).status_code == 403
    r = cliente.post("/api/piezas/t1/borrar", headers=cab, json={"estado": "borrador", "version": 1})
    assert r.status_code == 200 and borradas == ["t1"]


def test_puede_borrar():
    from ventolera import revision
    autor = {"usuario": "redactor", "rol": "redactor"}
    otro = {"usuario": "aprobador", "rol": "aprobador"}
    admin = {"usuario": "admin", "rol": "administrador"}
    for estado, esperado in [("borrador", True), ("rechazado", True),
                             ("en_revision", False), ("aprobado", False)]:
        p = {"autor": "redactor", "estado": estado}
        assert revision.puede_borrar(p, autor) is esperado
        assert revision.puede_borrar(p, admin) is esperado
        assert revision.puede_borrar(p, otro) is False


def test_filtro_propio_bloquea_antes_de_generar(cliente, almacen, monkeypatch):
    monkeypatch.setattr(main.config, "SIMULAR_BEDROCK", True)
    llamadas = []
    monkeypatch.setattr(main.imagenes, "generar", lambda *a: llamadas.append(a))
    r = cliente.post("/api/imagenes", json={"descripcion": "Zapatillas al estilo de Pixar"},
                     headers=_token(cliente, DISENADORA))
    assert r.status_code == 422 and r.json()["bloqueo"] is True
    assert "No cuenta para tu límite diario" in r.json()["detail"]
    assert cliente.eventos[-1] == ("disenador", "contenido_bloqueado")
    assert llamadas == []   # no se paga ninguna imagen


def test_guardrail_bloquea_la_propuesta_de_claude(cliente, almacen, monkeypatch):
    monkeypatch.setattr(main.config, "SIMULAR_BEDROCK", True)
    monkeypatch.setattr(main.textos.config, "SIMULAR_BEDROCK", True)
    bloqueo = main.moderacion.Revision(bloqueado=True, motivos=["insultos"], capa="guardrail")
    monkeypatch.setattr(main.moderacion, "revisar_texto",
                        lambda texto, fuente="INPUT": bloqueo if fuente == "OUTPUT"
                        else main.moderacion.Revision())
    r = cliente.post("/api/textos/t1/claude", headers=_token(cliente, REDACTORA), json={
        "texto": "tambien vendemos horchata", "operacion": "corregir", "base_version": 1})
    assert r.status_code == 422
    assert r.json()["detail"].startswith("Se ha descartado la propuesta de Claude")
    assert cliente.eventos[-1] == ("redactor", "contenido_bloqueado")


def _enviar(cliente, usuario=REDACTORA, version=1):
    return cliente.post("/api/piezas/t1/estado", headers=_token(cliente, usuario),
                        json={"accion": "enviar", "estado": "borrador", "version": version})


@pytest.fixture
def envio(almacen, monkeypatch):
    """Guardrail y cambio de estado de prueba; guarda lo que recibe cada uno."""
    llamadas = {"revisados": [], "enviados": [],
                "respuesta": main.moderacion.Revision(coste_usd=0.0003)}

    def revisar(texto, fuente="INPUT"):
        llamadas["revisados"].append((texto, fuente))
        return llamadas["respuesta"]

    monkeypatch.setattr(main.moderacion, "revisar_texto", revisar)
    monkeypatch.setattr(main.datos, "cambiar_estado",
                        lambda u, p, accion, comentario="", coste_moderacion_usd=None:
                        llamadas["enviados"].append((accion, coste_moderacion_usd)))
    return llamadas


def test_un_texto_a_mano_se_modera_al_enviarlo(cliente, envio):
    assert _enviar(cliente).status_code == 200
    assert envio["revisados"] == [("Hola", "INPUT")]
    assert envio["enviados"] == [("enviar", 0.0003)]   # el coste queda registrado


def test_un_texto_bloqueado_no_llega_al_aprobador(cliente, envio):
    envio["respuesta"] = main.moderacion.Revision(
        bloqueado=True, motivos=["insultos"], capa="guardrail", coste_usd=0.0003)
    r = _enviar(cliente)
    assert r.status_code == 422 and r.json()["bloqueo"] is True
    assert r.json()["detail"].startswith("No se ha enviado a revisión")
    assert "insultos" in r.json()["detail"]
    assert envio["enviados"] == []
    assert cliente.eventos[-1] == ("redactor", "contenido_bloqueado")


def test_si_el_guardrail_falla_el_texto_no_se_envia(cliente, envio, monkeypatch):
    def falla(*a, **k):
        raise main.moderacion.ErrorModeracion("No se ha podido revisar el contenido.")

    monkeypatch.setattr(main.moderacion, "revisar_texto", falla)
    assert _enviar(cliente).status_code == 502
    assert envio["enviados"] == []


def test_no_se_paga_la_moderacion_si_no_se_puede_enviar(cliente, almacen, envio):
    assert _enviar(cliente, APROBADOR).status_code == 403
    assert _enviar(cliente, version=7).status_code == 409   # otra persona ha guardado
    almacen["t1"]["briefing"] = ""
    assert _enviar(cliente).status_code == 422
    assert envio["revisados"] == []


def test_solo_se_modera_al_enviar_textos(cliente, almacen, envio):
    almacen["t1"]["estado"] = "en_revision"
    r = cliente.post("/api/piezas/t1/estado", headers=_token(cliente, APROBADOR),
                     json={"accion": "aprobar", "estado": "en_revision", "version": 1})
    almacen["i1"]["estado"] = "borrador"
    i = cliente.post("/api/piezas/i1/estado", headers=_token(cliente, DISENADORA),
                     json={"accion": "enviar", "estado": "borrador"})
    assert (r.status_code, i.status_code) == (200, 200)
    assert envio["revisados"] == []   # la imagen ya se revisó al generarla


def test_si_el_guardrail_falla_no_se_genera(cliente, almacen, monkeypatch):
    monkeypatch.setattr(main.config, "SIMULAR_BEDROCK", True)

    def falla(*a, **k):
        raise main.moderacion.ErrorModeracion("No se ha podido revisar el contenido.")

    monkeypatch.setattr(main.moderacion, "revisar_texto", falla)
    r = cliente.post("/api/imagenes", json={"descripcion": "una botella"},
                     headers=_token(cliente, DISENADORA))
    assert r.status_code == 502


def test_la_variedad_de_personas_llega_al_prompt(cliente, almacen, monkeypatch):
    monkeypatch.setattr(main.config, "SIMULAR_BEDROCK", True)
    cuerpos = []

    def generar(cuerpo, modelo):
        cuerpos.append(cuerpo)
        raise main.imagenes.ErrorGeneracion("parada aquí")

    monkeypatch.setattr(main.imagenes, "generar", generar)
    for marcada in (True, False):
        cliente.post("/api/imagenes", headers=_token(cliente, DISENADORA),
                     json={"descripcion": "Una persona corriendo", "diversidad": marcada})
    assert main.estilos.MITIGACION_DIVERSIDAD in cuerpos[0]["prompt"]
    assert main.estilos.MITIGACION_DIVERSIDAD not in cuerpos[1]["prompt"]


def test_encargo_solo_antes_de_enviar_o_con_cambios_pedidos(cliente, almacen, monkeypatch):
    class DynamoFalso:
        class exceptions:
            class ConditionalCheckFailedException(Exception):
                pass

        def update_item(self, **k):
            assert k["ConditionExpression"] == "estado = :e"
            almacen["t1"]["briefing"] = k["ExpressionAttributeValues"][":b"]["S"]

    monkeypatch.setattr(main.datos.aws, "dynamodb", lambda: DynamoFalso())
    cab = _token(cliente, REDACTORA)
    nuevo = {"encargo": "Otro encargo", "cliente": "Brisa"}
    for estado, codigo in [("en_revision", 422), ("aprobado", 422), ("rechazado", 200),
                           ("borrador", 200)]:
        almacen["t1"].update(estado=estado, briefing="Verano")
        r = cliente.put("/api/piezas/t1/encargo", headers=cab, json=nuevo)
        assert r.status_code == codigo, estado
        assert almacen["t1"]["briefing"] == ("Otro encargo" if codigo == 200 else "Verano")
        ficha = next(p for p in cliente.get("/api/piezas", headers=cab).json()["piezas"]
                     if p["activo_id"] == "t1")
        assert ficha["puede_editar_encargo"] is (codigo == 200)


def test_costes_solo_para_quien_puede_verlos(cliente, almacen, monkeypatch):
    monkeypatch.setattr(main.datos, "hoy", lambda: "2026-12-02")
    monkeypatch.setattr(main.datos, "nombres_usuarios", lambda: {"disenador": "Marta"})
    monkeypatch.setattr(main.datos, "eventos_del_dia", lambda dia: [
        {"dia": dia, "fecha_id": f"{dia}T10:00:00#a", "usuario": "disenador",
         "tipo": "imagen_generada", "coste_usd": 0.07}])
    assert cliente.get("/api/costes", headers=_token(cliente, REDACTORA)).status_code == 403
    cab = _token(cliente, APROBADOR)
    r = cliente.get("/api/costes", headers=cab).json()
    assert r["mes"] == "2026-12" and r["total_usd"] == 0.14
    assert cliente.get("/api/costes?mes=2027-01", headers=cab).status_code == 400


def test_la_variedad_no_se_pide_en_una_foto_de_producto(cliente, almacen, monkeypatch):
    # I48: con la casilla marcada salía una persona en una foto de zapatillas.
    monkeypatch.setattr(main.config, "SIMULAR_BEDROCK", True)
    guardado = {}

    def guardar(usuario, resultado, **campos):
        guardado.update(campos, prompt=resultado.prompt)
        raise main.HTTPException(status_code=418)

    monkeypatch.setattr(main.datos, "guardar_imagen", guardar)
    cliente.post("/api/imagenes", headers=_token(cliente, DISENADORA),
                 json={"descripcion": "Zapatillas sobre un banco, sin gente", "diversidad": True})
    assert main.estilos.MITIGACION_DIVERSIDAD not in guardado["prompt"]
    assert guardado["diversidad"] is None


# --- Mejoras de usabilidad (I49) ---------------------------------------------------

@pytest.mark.parametrize("estado, autor, enlazada", [
    ("rechazado", "disenador", "i1"),
    ("aprobado", "disenador", ""),      # ya no espera cambios
    ("rechazado", "otra", ""),          # no es suya
])
def test_la_imagen_rehecha_se_enlaza_con_la_devuelta(cliente, almacen, monkeypatch,
                                                     estado, autor, enlazada):
    monkeypatch.setattr(main.config, "SIMULAR_BEDROCK", True)
    almacen["i1"].update(estado=estado, autor=autor)
    guardado = {}

    def guardar(usuario, resultado, **datos_imagen):
        guardado.update(datos_imagen)
        return {**almacen["i1"], "activo_id": "i2", "estado": "borrador"}

    monkeypatch.setattr(main.datos, "guardar_imagen", guardar)
    r = cliente.post("/api/imagenes", headers=_token(cliente, DISENADORA),
                     json={"descripcion": "una botella", "sustituye_a": "i1"})
    assert r.status_code == 200
    assert guardado["sustituye_a"] == enlazada


def test_la_ficha_de_la_imagen_rehecha_trae_la_anterior(cliente, almacen, monkeypatch):
    almacen["i2"] = {**almacen["i1"], "activo_id": "i2", "estado": "en_revision",
                     "sustituye_a": "i1"}
    monkeypatch.setattr(main.datos, "listar_comentarios",
                        lambda i: [{"tipo": "comentario", "texto": f"de {i}", "autor": "aprobador"}])
    r = cliente.get("/api/piezas/i2", headers=_token(cliente, APROBADOR)).json()
    assert r["anterior"]["pieza"]["activo_id"] == "i1"
    assert "s3_key" not in r["anterior"]["pieza"]
    assert r["anterior"]["comentarios"][0]["texto"] == "de i1"
    del almacen["i1"]   # si la han borrado, la ficha se abre igual
    r = cliente.get("/api/piezas/i2", headers=_token(cliente, APROBADOR))
    assert r.status_code == 200 and "anterior" not in r.json()


def test_ajustes_del_texto(cliente, almacen, monkeypatch):
    guardado = []
    monkeypatch.setattr(main.datos, "guardar_ajustes_texto",
                        lambda u, p, tono, marcas: guardado.append((p["activo_id"], tono, marcas)))
    cuerpo = {"tono": "cercano", "marcas": ["Brisa Aire"]}
    r = cliente.put("/api/textos/t1/ajustes", headers=_token(cliente, REDACTORA), json=cuerpo)
    assert r.status_code == 200 and guardado == [("t1", "cercano", ["Brisa Aire"])]


def test_ajustes_no_con_el_texto_en_revision_ni_sin_permiso(cliente, almacen):
    cuerpo = {"tono": "cercano", "marcas": []}
    almacen["t1"]["estado"] = "en_revision"
    r = cliente.put("/api/textos/t1/ajustes", headers=_token(cliente, REDACTORA), json=cuerpo)
    assert r.status_code == 422
    r = cliente.put("/api/textos/t1/ajustes", headers=_token(cliente, APROBADOR), json=cuerpo)
    assert r.status_code == 403
