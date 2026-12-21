"""Resumen del gasto en IA de un mes (R13), sin AWS para poder probarlo con pytest.

Sale del registro de eventos, donde cada llamada de pago guarda su coste
calculado con los precios de costes.py. No es la factura: solo incluye lo que se
hace desde la app (no los scripts de pruebas) y no lleva impuestos.
"""

import re
from collections import defaultdict
from datetime import date, timedelta

from ventolera import costes

OPERACIONES = {
    "imagen": "Generar imagen",
    "imagen_descartada": "Imagen descartada por moderación",
    "resumir": "Resumir texto",
    "expandir": "Expandir texto",
    "corregir": "Corregir texto",
    "variaciones": "Variaciones de texto",
    "texto_descartado": "Propuesta descartada por moderación",
    "moderacion": "Moderación (Guardrails)",
    "otros": "Otros",
}


def dias_del_mes(mes, hoy):
    """Días de un mes AAAA-MM en texto, hasta hoy. ValueError si no es válido o es futuro."""
    if not re.fullmatch(r"\d{4}-\d{2}", mes):
        raise ValueError("El mes debe tener el formato AAAA-MM.")
    dia = date.fromisoformat(f"{mes}-01")
    ultimo = date.fromisoformat(hoy)
    if dia > ultimo:
        raise ValueError("Ese mes todavía no ha llegado.")
    dias = []
    while dia <= ultimo and dia.isoformat()[:7] == mes:
        dias.append(dia.isoformat())
        dia += timedelta(days=1)
    return dias


def _operacion(evento):
    tipo = evento["tipo"]
    if tipo == "imagen_generada":
        return "imagen"
    if tipo == "edicion_propuesta":
        operacion = evento.get("operacion")
        return operacion if operacion in OPERACIONES else "otros"
    if tipo == "contenido_bloqueado":
        return "imagen_descartada" if evento.get("donde") == "imagen" else "texto_descartado"
    return "otros"


def resumir(eventos, dias):
    """Total del mes y desglose por día, persona y operación.

    La moderación va en su propia línea, para que el coste medio de una imagen o
    de una edición sea solo el del modelo. Lo simulado no cuenta.
    """
    por_dia = dict.fromkeys(dias, 0.0)
    personas = defaultdict(lambda: {"coste_usd": 0.0, "imagenes": 0, "ediciones": 0})
    operaciones = defaultdict(lambda: {"llamadas": 0, "coste_usd": 0.0})
    detalle = []
    for e in eventos:
        modelo_usd = float(e.get("coste_usd") or 0)
        moderacion_usd = float(e.get("coste_moderacion_usd") or 0)
        if e.get("modelo") == costes.MODELO_SIMULADO or not modelo_usd + moderacion_usd:
            continue
        por_dia[e["dia"]] = por_dia.get(e["dia"], 0.0) + modelo_usd + moderacion_usd
        persona = personas[e["usuario"]]
        persona["coste_usd"] += modelo_usd + moderacion_usd
        persona["imagenes"] += e["tipo"] == "imagen_generada"
        persona["ediciones"] += e["tipo"] == "edicion_propuesta"
        operacion = _operacion(e)
        if modelo_usd:
            operaciones[operacion]["llamadas"] += 1
            operaciones[operacion]["coste_usd"] += modelo_usd
        if moderacion_usd:
            operaciones["moderacion"]["llamadas"] += 1
            operaciones["moderacion"]["coste_usd"] += moderacion_usd
        detalle.append({
            "fecha": e["fecha_id"].split("#")[0], "usuario": e["usuario"],
            "operacion": OPERACIONES[operacion if modelo_usd else "moderacion"],
            "modelo": e.get("modelo", ""), "coste_modelo_usd": modelo_usd,
            "coste_moderacion_usd": moderacion_usd})

    def ordenar(filas):
        return sorted(filas, key=lambda f: f["coste_usd"], reverse=True)

    def medio(claves):
        filas = [operaciones[c] for c in claves if c in operaciones]
        llamadas = sum(f["llamadas"] for f in filas)
        return round(sum(f["coste_usd"] for f in filas) / llamadas, 6) if llamadas else None

    return {
        "total_usd": round(sum(por_dia.values()), 6),
        "medio_imagen_usd": medio(["imagen"]),
        "medio_edicion_usd": medio(["resumir", "expandir", "corregir", "variaciones"]),
        "por_dia": [{"dia": d, "coste_usd": round(c, 6)} for d, c in sorted(por_dia.items())],
        "por_persona": ordenar({"usuario": u, **p, "coste_usd": round(p["coste_usd"], 6)}
                               for u, p in personas.items()),
        "por_operacion": ordenar({
            "operacion": OPERACIONES[o], "llamadas": v["llamadas"],
            "coste_usd": round(v["coste_usd"], 6),
            "medio_usd": round(v["coste_usd"] / v["llamadas"], 6)}
            for o, v in operaciones.items()),
        "detalle": detalle,
    }
