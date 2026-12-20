"""API de Ventolera Studio para el frontal en React.

Corre en AWS Lambda detrás de una URL de función (Mangum traduce el evento
de Lambda a una petición de FastAPI). Toda la lógica sigue en el paquete
ventolera/, el mismo que usa la versión de Streamlit; aquí solo están las
rutas, el login con token y la traducción de errores a códigos HTTP.

En Lambda las credenciales de AWS las da el rol de la función: no hay clave
de acceso en ningún sitio.
"""

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from mangum import Mangum
from pydantic import BaseModel, Field

from api import tokens
from ventolera import acceso, datos
from ventolera.permisos import PermisoDenegado

app = FastAPI(title="Ventolera Studio API", docs_url=None, redoc_url=None)


# --- Errores -----------------------------------------------------------------

@app.exception_handler(PermisoDenegado)
def _permiso_denegado(request: Request, error: PermisoDenegado):
    # La API vuelve a comprobar cada permiso (R8): el frontal solo oculta botones.
    return JSONResponse(status_code=403, content={"detail": "Tu rol no permite hacer esto."})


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


@app.get("/api/yo")
def yo(usuario=Depends(usuario_actual)):
    return {"usuario": usuario}


# Punto de entrada de Lambda. lifespan="off" porque la app no tiene tareas de
# arranque ni de cierre.
handler = Mangum(app, lifespan="off")
