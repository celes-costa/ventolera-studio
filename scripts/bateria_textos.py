"""Batería de pruebas de edición de textos (R5 y comparativa de AI First).

Pasa once textos de marketing de clientes ficticios (los cinco originales y los
añadidos en I64, que se informan aparte) por las cuatro operaciones
(resumir, expandir, corregir y variaciones) con el mismo prompt que usa la app
(ventolera/textos.py) y mide, para cada modelo:

  - Corregir: cuántos de los 10 errores sembrados arregla.
  - Las cuatro operaciones: si conserva cifras, fechas y marcas (los mismos
    avisos que ve el redactor en la app).
  - Resumir: si cumple R5 en cada texto, es decir, si acorta al menos un 40 % (en
    caracteres) sin perder ninguna cifra, fecha ni marca.
  - Variaciones: si llegan las tres y si se parecen poco entre sí.
  - Tokens, coste y segundos de cada llamada.

Uso en AWS CloudShell, con el usuario administrador (la app no tiene permisos
de AWS Marketplace y la primera llamada a un modelo puede necesitarlos):

    git clone https://github.com/celes-costa/ventolera-studio.git
    cd ventolera-studio
    python3 scripts/bateria_textos.py              # solo el modelo de la app
    python3 scripts/bateria_textos.py --comparar   # y además Claude Sonnet 4.6
    python3 scripts/bateria_textos.py --operaciones resumir,corregir   # solo algunas
    python3 scripts/bateria_textos.py --solo-sonnet                     # solo Sonnet 4.6
    python3 scripts/bateria_textos.py --solo-sonnet --operaciones resumir   # la prueba de I64

Antes de llamar a Bedrock enseña el coste estimado y pide confirmación (--si la omite).
Con --simular no llama a nada (sirve para probar el script).
Deja informe_textos_HHMMSS.json y un resumen en Markdown en la carpeta prueba_textos/.
"""

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import boto3  # noqa: E402
from botocore.exceptions import ClientError  # noqa: E402

from ventolera import config, costes, textos  # noqa: E402

SONNET = "us.anthropic.claude-sonnet-4-6"
SALIDA = Path("prueba_textos")

# Clientes ficticios. Cada texto lleva dos errores sembrados: (incorrecto, correcto).
TEXTOS = [
    {
        "cliente": "Horchatería Ventolera", "marcas": ["Ventolera"],
        "texto": ("Este verano llega a nuestras tiendas la nueva horchata Ventolera, echa con "
                  "chufa de Valencia y sin azúcares añadidos. Por solo 2,95 € la botella de 1 "
                  "litro, haber quien se resiste. Disponible del 01/07/2026 al 31/08/2026 en "
                  "las 12 tiendas de la Comunitat."),
        "errores": [("echa con", "hecha con"), ("haber quien", "a ver quién")],
    },
    {
        "cliente": "Brisa Fit (gimnasio)", "marcas": ["Brisa Fit"],
        "texto": ("Apuntate a Brisa Fit en enero y entrena sin matricula. La cuota es de "
                  "29,90 € al mes durante los 3 primeros meses, con acceso a todas las clases "
                  "dirigidas. La oferta termina el 15/01/2027."),
        "errores": [("Apuntate", "Apúntate"), ("sin matricula", "sin matrícula")],
    },
    {
        "cliente": "Librería Alborada", "marcas": ["Alborada"],
        "texto": ("El proximo sábado presentamos en Librería Alborada la novela de una autora "
                  "valenciana. Empezamos a las 18:00 y habrá firma de ejemplares. Si compras "
                  "el libro en la web, el envio es gratuito a partir de 20 €."),
        "errores": [("El proximo", "El próximo"), ("el envio", "el envío")],
    },
    {
        "cliente": "Bodegas Viña Arrel", "marcas": ["Viña Arrel"],
        "texto": ("Descubre el tinto Viña Arrel de la cosecha 2024, con 14,5 % vol. y doce "
                  "meses en barrica. Valla experiencia para acompañar carnes y quesos curados, "
                  "y tambien para regalar. Precio de lanzamiento: 18 € la botella."),
        "errores": [("Valla experiencia", "Vaya experiencia"), ("tambien", "también")],
    },
    {
        "cliente": "Clínica Sonrisa Mar", "marcas": ["Sonrisa Mar"],
        "texto": ("En Clínica Sonrisa Mar tu primera revision cuesta solo 39 € e incluye "
                  "limpieza y radiografía. Pide cita en la web o llámanos; la promoción es "
                  "válida hasta el 30/06/2027. Hechale un vistazo a nuestros horarios de tarde."),
        "errores": [("primera revision", "primera revisión"), ("Hechale", "Échale")],
    },
]

# Textos añadidos después de cambiar el prompt de resumir (I64). Se informan aparte
# para ver si la mejora vale también con textos que no se usaron para diseñarla.
NUEVOS = [
    {
        "cliente": "Hotel Cala Serena", "marcas": ["Cala Serena"],
        "texto": ("Reserva tu escapada de primavera en Hotel Cala Serena antes del 15/03/2027 y "
                  "llevate un 20 % de descuento en estancias de 2 noches o mas. El desayuno está "
                  "incluido y puedes cancelar gratis hasta 48 horas antes de la llegada."),
        "errores": [("llevate", "llévate"), ("o mas", "o más")],
    },
    {
        "cliente": "Academia Puente Norte", "marcas": ["Puente Norte"],
        "texto": ("Ya está abierta la matrícula en Academia Puente Norte para preparar el examen "
                  "de inglés B2. Son 60 horas de clase en grupos de 8 personas, de 18:30 a 20:00, "
                  "y el curso empieza el 1 de febrero de 2027. Cuesta 245 € e incluye el "
                  "material. Apuntate en la web o ven ha conocernos."),
        "errores": [("Apuntate", "Apúntate"), ("ven ha conocernos", "ven a conocernos")],
    },
    {
        "cliente": "Café Monte Umbría", "marcas": ["Monte Umbría"],
        "texto": ("Café Monte Umbría estrena un tueste natural 100 % arábica, con notas de cacao "
                  "y avellana, pensado para los que disfrutan del cafe sin prisas. El paquete de "
                  "250 g cuesta 6,75 € y ya está en más de 1.200 puntos de venta. Pruebalo este "
                  "otoño y cuéntanos que te parece."),
        "errores": [("del cafe", "del café"), ("Pruebalo", "Pruébalo")],
    },
]
# Añadidos después de ver la primera ronda (7 de 8), por el mismo motivo: los tres
# anteriores ya se conocían al hacer el segundo ajuste del prompt.
NUEVOS_2 = [
    {
        "cliente": "Taller Rueda Clara", "marcas": ["Rueda Clara"],
        "texto": ("En Taller Rueda Clara ponemos a punto tu bicicleta antes de la primavera. La "
                  "revision completa cuesta 35 €, sin cita previa, y si gastas más de 60 € en "
                  "repuestos la mano de obra te sale gratis. Solo hasta el 20/03/2027, de lunes "
                  "a viernes. Traela y te la devolvemos en 24 horas."),
        "errores": [("revision", "revisión"), ("Traela", "Tráela")],
    },
    {
        "cliente": "Teatro La Farola", "marcas": ["La Farola"],
        "texto": ("Vuelve la comedia a Teatro La Farola con 6 únicas funciones, del 05/02/2027 al "
                  "14/02/2027. Las entradas cuestan desde 14 € y los menores de 12 años entran "
                  "gratis si van acompañados. No te quedes sin sitio: el aforo es limitado y las "
                  "ultimas veces se agotaron las entradas. Compralas en la web."),
        "errores": [("ultimas", "últimas"), ("Compralas", "Cómpralas")],
    },
    {
        "cliente": "Muebles Nogal Vivo", "marcas": ["Nogal Vivo", "Serie Duna"],
        "texto": ("Muebles Nogal Vivo presenta la Serie Duna, una colección de mesas y sillas de "
                  "madera maciza con acabados naturales, pensada para comedores pequeños. La mesa "
                  "cuesta 389 € y puedes pagarla en 10 meses sin intereses. El envio es gratuito "
                  "en pedidos de más de 150 € y tienes 30 días para devolverla. Ven haber la "
                  "colección a nuestra tienda."),
        "errores": [("El envio", "El envío"), ("Ven haber", "Ven a ver")],
    },
]
CASOS = TEXTOS + NUEVOS + NUEVOS_2

# Pausa entre llamadas: una cuenta nueva tiene cuotas bajas y la primera
# batería recibió un ThrottlingException (19/12).
PAUSA_SEGUNDOS = 2

# Tokens orientativos por llamada para la estimación previa (sin razonamiento).
TOKENS_ESTIMADOS = {"resumir": (450, 120), "expandir": (450, 350),
                    "corregir": (450, 120), "variaciones": (450, 450)}


def aparece(fragmento, texto):
    """Busca un fragmento como palabras completas, sin distinguir mayúsculas."""
    return re.search(rf"(?<!\w){re.escape(fragmento)}(?!\w)", texto, re.IGNORECASE) is not None


def errores_corregidos(errores, salida):
    """Un error cuenta como corregido si desaparece la forma mala y aparece la buena."""
    return [not aparece(mal, salida) and aparece(bien, salida) for mal, bien in errores]


def grupo_de(n):
    """Ronda a la que pertenece el texto n (los textos se numeran desde 1)."""
    if n <= len(TEXTOS):
        return "original"
    return "añadido 1" if n <= len(TEXTOS + NUEVOS) else "añadido 2"


def estimar(modelos, operaciones):
    total = 0.0
    for modelo in modelos:
        for entrada, salida in (TOKENS_ESTIMADOS[op] for op in operaciones):
            total += costes.coste_texto(modelo, entrada, salida) * len(CASOS)
    return total


def llamar(cliente, peticion, simular, texto, operacion):
    if simular:
        salida, entrada_tokens, salida_tokens = textos._simular(texto, operacion)
        return salida, entrada_tokens, salida_tokens, 0.0
    time.sleep(PAUSA_SEGUNDOS)
    inicio = time.time()
    respuesta = cliente.converse(**peticion)
    salida, entrada_tokens, salida_tokens = textos.leer_respuesta(respuesta)
    return salida, entrada_tokens, salida_tokens, round(time.time() - inicio, 1)


def probar(modelo, cliente, simular, operaciones):
    filas = []
    for n, caso in enumerate(CASOS, start=1):
        for operacion in operaciones:
            peticion = textos.construir_peticion(caso["texto"], operacion, model_id=modelo,
                                                 marcas=caso["marcas"])
            fila = {"modelo": modelo, "texto": n, "operacion": operacion,
                    "grupo": grupo_de(n)}
            try:
                salida, ent, sal, seg = llamar(cliente, peticion, simular, caso["texto"], operacion)
            except (ClientError, textos.ErrorEdicion) as error:
                fila.update(ok=False, error=str(error))
                print(f"  T{n} {operacion}: ERROR {error}")
                filas.append(fila)
                continue
            partes = textos.partir_variaciones(salida) if operacion == "variaciones" else [salida]
            avisos = [textos.revisar(caso["texto"], p, operacion, caso["marcas"]) for p in partes]
            fila.update(
                ok=True, segundos=seg, tokens_entrada=ent, tokens_salida=sal,
                coste_usd=0.0 if simular else costes.coste_texto(modelo, ent, sal),
                avisos=sum(len(a) for a in avisos), detalle_avisos=avisos, salida=salida,
            )
            if operacion == "corregir":
                fila["errores_corregidos"] = sum(errores_corregidos(caso["errores"], salida))
            if operacion == "resumir":
                fila["longitud_relativa"] = round(len(salida) / len(caso["texto"]), 2)
                # revisar() avisa si falta un dato o una marca o si no acorta un 40 %.
                fila["cumple_r5"] = fila["avisos"] == 0
            if operacion == "variaciones":
                fila["variaciones"] = len(partes)
                pares = [textos.similitud(a, b) for a, b in combinations(partes, 2)]
                fila["parecido_medio"] = round(sum(pares) / len(pares), 2) if pares else None
            print(f"  T{n} {operacion}: {ent}+{sal} tokens, {fila['coste_usd']:.5f} USD, "
                  f"{seg} s, {fila['avisos']} avisos")
            filas.append(fila)
    return filas


def resumen(modelo, filas):
    buenas = [f for f in filas if f["ok"]]
    por_op = {op: [f for f in buenas if f["operacion"] == op] for op in textos.OPERACIONES}
    corregidos = sum(f.get("errores_corregidos", 0) for f in por_op["corregir"])
    sembrados = sum(len(c["errores"]) for c in CASOS)
    coste = sum(f["coste_usd"] for f in buenas)
    lineas = [f"### {costes.nombre_modelo_texto(modelo)}", "",
              f"- Llamadas correctas: {len(buenas)} de {len(filas)}",
              *([f"- Errores sembrados corregidos: {corregidos} de {sembrados}"]
                if por_op["corregir"] else []),
              f"- Propuestas sin ningún aviso: {sum(1 for f in buenas if f['avisos'] == 0)} de {len(buenas)}",
              f"- Coste total: {coste:.4f} USD; por edición: {coste / max(len(buenas), 1):.5f} USD", "",
              "| Operación | Tokens entrada (media) | Tokens salida (media) | Coste medio (USD) | Segundos (media) | Avisos |",
              "|---|---|---|---|---|---|"]
    for op, lista in por_op.items():
        if not lista:
            continue
        media = lambda clave: sum(f[clave] for f in lista) / len(lista)  # noqa: E731
        lineas.append(f"| {textos.OPERACIONES[op]['nombre']} | {media('tokens_entrada'):.0f} | "
                      f"{media('tokens_salida'):.0f} | {media('coste_usd'):.5f} | "
                      f"{media('segundos'):.1f} | {sum(f['avisos'] for f in lista)} |")
    resumir = [f["longitud_relativa"] for f in por_op["resumir"]]
    variaciones = por_op["variaciones"]
    if resumir:
        lineas += ["", f"- Resumir: longitud media {sum(resumir) / len(resumir):.0%} del original", "",
                   "| Resumen del texto | Longitud | ¿Cumple R5? | Avisos |", "|---|---|---|---|"]
        for f in por_op["resumir"]:
            avisos = " ".join(a for lista in f["detalle_avisos"] for a in lista) or "ninguno"
            lineas.append(f"| {f['texto']} ({f['grupo']}) | "
                          f"{f['longitud_relativa']:.0%} | {'Sí' if f['cumple_r5'] else 'No'} | {avisos} |")
        for grupo, casos in (("original", TEXTOS), ("añadido 1", NUEVOS), ("añadido 2", NUEVOS_2)):
            # Una llamada fallida no cumple: divido entre los textos, no entre las respuestas.
            cumplen = sum(f["cumple_r5"] for f in por_op["resumir"] if f["grupo"] == grupo)
            lineas.append(f"\n- Grupo {grupo}: {cumplen} de {len(casos)} resúmenes cumplen R5")
    if variaciones:
        completas = sum(1 for f in variaciones if f["variaciones"] == 3)
        parecidos = [f["parecido_medio"] for f in variaciones if f["parecido_medio"] is not None]
        media_parecido = f"{sum(parecidos) / len(parecidos):.2f}" if parecidos else "sin datos"
        lineas.append(f"- Variaciones: {completas} de {len(variaciones)} con tres versiones; "
                      f"parecido medio entre ellas {media_parecido} (0 = nada, 1 = iguales)")
    return "\n".join(lineas)


def main():
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--comparar", action="store_true", help="probar también Claude Sonnet 4.6")
    argumentos.add_argument("--solo-sonnet", action="store_true", help="probar solo Claude Sonnet 4.6")
    argumentos.add_argument("--operaciones", default=",".join(textos.OPERACIONES),
                            help="operaciones separadas por comas (por defecto, las cuatro)")
    argumentos.add_argument("--simular", action="store_true", help="no llamar a Bedrock")
    argumentos.add_argument("--si", action="store_true", help="no pedir confirmación del coste")
    opciones = argumentos.parse_args()

    operaciones = [op.strip() for op in opciones.operaciones.split(",") if op.strip()]
    desconocidas = [op for op in operaciones if op not in textos.OPERACIONES]
    if desconocidas:
        sys.exit(f"Operaciones desconocidas: {', '.join(desconocidas)}")
    if opciones.solo_sonnet:
        modelos = [SONNET]
    else:
        modelos = [config.MODELO_TEXTO] + ([SONNET] if opciones.comparar else [])
    llamadas = len(CASOS) * len(operaciones) * len(modelos)
    print(f"Modelos: {', '.join(costes.nombre_modelo_texto(m) for m in modelos)}")
    print(f"Operaciones: {', '.join(operaciones)}")
    print(f"Llamadas: {llamadas}. Coste estimado: unos {estimar(modelos, operaciones):.2f} USD")
    if not (opciones.simular or opciones.si):
        # Solo letras: al pegar en CloudShell la respuesta puede llegar con
        # caracteres de control alrededor y no se reconocía la "s" (19/12).
        respuesta = re.sub(r"[^a-zñí]", "", input("¿Seguir? (s/n) ").lower())
        if respuesta not in ("s", "si", "sí"):
            print(f"Cancelado (respuesta leída: {respuesta!r}). Usa --si para no preguntar.")
            return

    SALIDA.mkdir(exist_ok=True)
    region = os.getenv("REGION_TEXTO", config.REGION_TEXTO)
    cliente = None if opciones.simular else boto3.client("bedrock-runtime", region_name=region)
    filas = []
    for modelo in modelos:
        print(f"\n{costes.nombre_modelo_texto(modelo)} ({modelo})")
        filas += probar(modelo, cliente, opciones.simular, operaciones)

    informe = {"fecha": datetime.now().isoformat(timespec="seconds"), "region": region,
               "simulado": opciones.simular, "modelos": modelos, "operaciones": operaciones,
               "resultados": filas}
    # Un archivo por ejecución, para que una prueba no pise la anterior.
    nombre = f"informe_textos_{datetime.now():%H%M%S}.json"
    (SALIDA / nombre).write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding="utf-8")
    texto = "\n\n".join(resumen(m, [f for f in filas if f["modelo"] == m]) for m in modelos)
    (SALIDA / "resumen.md").write_text(texto + "\n", encoding="utf-8")
    print("\n" + texto)
    print(f"\nGuardado en {SALIDA}/{nombre}. Pásame ese archivo (no contiene claves).")


if __name__ == "__main__":
    main()
