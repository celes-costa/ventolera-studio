"""Cómo se entregan las piezas al frontal.

Cada pieza va con lo que este usuario puede hacer con ella, calculado con las
mismas reglas de revision.py que usa Streamlit. Así el frontal no repite
ninguna regla: solo pinta lo que le llega, y la API las vuelve a comprobar
cuando el usuario actúa.
"""

from ventolera import datos, revision
from ventolera.permisos import puede

# Campos internos que el navegador no necesita.
_OCULTOS = {"s3_key", "mini_key"}


def visible(pieza, usuario):
    return pieza["tipo"] == "texto" or puede(usuario["rol"], "ver_galeria")


def pieza(p, usuario):
    salida = {k: v for k, v in p.items() if k not in _OCULTOS}
    le_toca, frase = revision.turno(p, usuario)
    salida.update(
        acciones=revision.acciones_posibles(p, usuario),
        me_toca=revision.me_toca(p, usuario),
        turno={"le_toca": le_toca, "frase": frase},
        a_quien_le_toca=revision.a_quien_le_toca(p),
        falta_para_enviar=revision.falta_para_enviar(p),
        puede_descargar=revision.puede_descargar_para_publicar(p, usuario),
        puede_editar_encargo=revision.puede_editar_encargo(p, usuario),
        puede_borrar=revision.puede_borrar(p, usuario),
        sustituida=revision.sustituida(p),
    )
    if p["tipo"] == "imagen" and p.get("s3_key"):
        # URL prefirmada de 15 minutos para verla (R3). Firmar es un cálculo
        # local: no hace ninguna llamada a S3.
        salida["url"] = datos.url_para_ver(p["s3_key"])
        # Copia pequeña para las listas; si aún no existe, la grande (I50).
        salida["miniatura"] = datos.url_para_ver(p.get("mini_key") or p["s3_key"])
    return salida


def comentario(c, p, usuario):
    return {**c, "puede_resolver": c.get("tipo") == "comentario"
            and revision.puede_resolver(c, p, usuario)}
