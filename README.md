# Ventolera Studio

Aplicación web del caso práctico 3 de la asignatura Generative AI (IEP). Con ella, los diseñadores y redactores de **Ventolera Creativa**, una agencia de marketing ficticia de Valencia, generan imágenes con Stability AI y editan textos con Claude sobre Amazon Bedrock, y luego los comentan y aprueban en un solo sitio.

**Aplicación:** https://ventolera-studio.amplify.app (acceso con los usuarios de prueba; las contraseñas se entregan aparte, no están en el repositorio).

Todo lo que se cuenta de la agencia (plantilla, clientes, volumen de piezas) son supuestos para el caso.

## Guía de prueba (5 minutos)

Hay un usuario por rol: `disenador`, `redactor`, `aprobador` y `admin`. Las contraseñas de los tres primeros se facilitan con la entrega. La de `admin` no, porque puede borrar piezas de los demás, y para esta guía no hace falta. Generar una imagen cuesta unos 0,07 USD y tarda entre 10 y 45 segundos; hay un límite diario por persona.

1. **Entra como `disenador`** y pulsa "Generar imagen", en Inicio o en la Galería. Pulsa el ejemplo "Producto", elige un estilo y genera. Después completa el cliente y el encargo y envía la imagen a revisión.
2. **Entra como `redactor`** > Textos. Crea un texto corto con alguna errata y una cifra, pulsa "Corregir" y mira la comparación antes de aceptar. Rellena el cliente y el encargo y envíalo a revisión.
3. **Entra como `aprobador`**. En Inicio, "Esperan algo de ti" tiene las dos piezas. Aprueba la imagen y pide cambios en el texto con un comentario.
4. **Vuelve como `redactor`**. La petición aparece junto al editor. Corrige y pulsa "Guardar y reenviar a revisión".
5. **Vuelve como `aprobador`** > Costes, para ver lo que ha gastado cada persona y cada operación. En Inicio está el registro de actividad del día.

Para ver la moderación sin gastar, pide en Generar una imagen "al estilo de Pixar": se bloquea antes de llamar al modelo y explica el motivo.

## Estado

| Bloque | Requisitos | Estado |
|---|---|---|
| 1. Generación de imágenes | R1, R2, R3 | Hecho y probado con Bedrock real |
| 2. Edición de contenido | R4, R5, R6 | Hecho y probado con Claude real; baterías de R5 con Sonnet 4.6 para corregir y resumir y Haiku 4.5 para el resto |
| 3. Colaboración | R7, R8, R9 | Hecho y probado en la aplicación publicada con los cuatro roles, incluido el conflicto entre dos sesiones |
| 4. Ética y seguridad | R10, R11, R12 | Hecho y probado en real: filtro propio, Guardrails (batería 9/10 sin falsos positivos), prueba de sesgo con mitigación y página de uso responsable. |
| 5. Despliegue y medición | R13, R14 | Panel de costes hecho, con datos reales y cuadrado con Cost Explorer. R14: reintentos y límite diario hechos |

## Cómo funciona

```
Navegador ──> Amplify Hosting: la web en React (carpeta web/)
    │
    └─HTTPS + token──> AWS Lambda en Oregón: la API en Python (carpeta api/)
                         ├─ Bedrock: Stability Control Structure y Style Guide para las imágenes
                         ├─ Bedrock: Claude Sonnet 4.6 para corregir y resumir, Haiku 4.5 para el resto (D22, D39)
                         ├─ Bedrock Guardrails: moderación de lo que entra y lo que sale (D30)
                         ├─ S3 privado, cifrado SSE-KMS: las imágenes
                         └─ DynamoDB cifrado: usuarios, piezas, versiones, comentarios y eventos (auditoría y costes)
```

El navegador solo habla con la API. La API no tiene claves de AWS: usa los permisos del rol de la función de Lambda. Empezamos con Streamlit y el 20/12 pasamos a React (D29). La versión de Streamlit (`app.py` y `paginas/`) se conserva como respaldo en https://ventolera-studio.streamlit.app y comparte la lógica del paquete `ventolera/`, pero no tiene Guardrails ni las últimas mejoras.

Algunos detalles que conviene saber:

- **Las llamadas de pago solo se hacen al pulsar un botón.** Antes de generar una imagen se ve el precio y la espera aproximada.
- **Qué modelo genera las imágenes.** Stable Image Core y SD 3.5 Large pasaron a Legacy en Bedrock y una cuenta nueva ya no puede usarlos (I10). Por eso usamos dos servicios de imagen de Stability que la cuenta sí puede usar: Control Structure, que con un lienzo liso y muy poca influencia funciona como texto a imagen, y Style Guide, que copia el estilo de una imagen que sube el usuario. Los dos cuestan 0,07 USD por imagen y en las primeras pruebas tardaron entre 9 y 44 s (D18, I13). Riesgo conocido: según la documentación de AWS, todos los modelos de Stability en Bedrock, estos dos incluidos, están en Legacy desde el 09/11/2026 y dejan de funcionar el 09/05/2027, y Bedrock no ofrece ningún modelo de Stability que los sustituya. Para la demo y la entrega no cambia nada; en producción habría que migrar antes de esa fecha (I24).
- **Modo simulado.** Con `SIMULAR_BEDROCK=1` la API no llama a Bedrock: dibuja un degradado con el prompt y no cuesta nada. S3 y DynamoDB sí son reales. Sirve para enseñar la app sin gastar.

## Estructura

```
web/                    La web en React (Vite y Mantine)
  src/paginas/          Login, Inicio, Tablero, Generar, Textos, Galería, Costes, Uso responsable
  src/componentes/      Tarjeta de pieza, cabecera de revisión, encargo y comentarios
api/                    La API en Python (FastAPI) para Lambda; rutas en api/README.md
  main.py               Rutas
  template.yaml         Función, permisos y guardrail (AWS SAM)
  desplegar.sh          Despliegue desde CloudShell
ventolera/              La lógica, sin nada de la web
  permisos.py           Roles y matriz de permisos (R8)
  acceso.py             Comprobación de usuario y contraseña
  imagenes.py           Petición a Stability, lectura de la respuesta, modo simulado
  estilos.py            Los estilos como plantillas de prompt (R2) y la indicación de diversidad
  textos.py             Edición de textos con Claude y avisos de R5
  revision.py           Reglas del flujo de revisión (R9, R11)
  moderacion.py         Filtro propio y Guardrails (R12)
  datos.py              DynamoDB y S3
  costes.py, gasto.py   Precios de AWS (18/12/2026) y resumen del gasto por mes (R13)
app.py, paginas/        Versión anterior en Streamlit (respaldo)
scripts/                Tablas, usuarios, prueba de humo y baterías de textos, moderación y sesgo
iam/                    Permisos mínimos de la app
tests/                  Pruebas con pytest (no llaman a AWS)
evidencias/             Capturas e informes de las pruebas
ITERACIONES.md          Problemas encontrados y cómo se resolvieron
DECISIONES.md           Decisiones con alternativas y motivo
```

## Puesta en marcha (sin instalar nada en tu equipo)

Todo se hace desde el navegador: AWS CloudShell para preparar AWS y desplegar la API, y Amplify Hosting para publicar la web.

### 1. Tablas y usuarios, en AWS CloudShell

Entra en la consola de AWS con tu usuario administrador, comprueba arriba a la derecha que la región es **Oregon (us-west-2)** y abre CloudShell (icono `>_` de la barra superior). Cuando aparezca el terminal, pega:

```bash
git clone https://github.com/celes-costa/ventolera-studio.git
cd ventolera-studio
python3 scripts/crear_tablas.py
pip3 install bcrypt
```

Después crea un usuario por rol. Cada comando pide la contraseña dos veces (no se ve al escribir; mínimo 10 caracteres):

```bash
python3 scripts/crear_usuarios.py admin "Admin" administrador
python3 scripts/crear_usuarios.py disenador "Lucía (diseño)" disenador
python3 scripts/crear_usuarios.py redactor "Pablo (redacción)" redactor
python3 scripts/crear_usuarios.py aprobador "Marta (cuentas)" aprobador
```

### 2. Permisos de la app, en IAM

Las políticas en línea de un usuario no pueden pasar de 2.048 caracteres (sin contar espacios) y la nuestra ronda los 2.500, así que va como política administrada por el cliente, que admite 6.144 (I11).

1. IAM > Policies > Create policy > pestaña JSON. Borra lo que haya, pega `iam/politica_ventolera_app.json` cambiando `<ID_CUENTA>` por el ID de la cuenta (12 cifras) y `<BUCKET>` por el nombre del bucket, y pulsa Next.
2. Nombre: `ventolera-app-politica` > Create policy.
3. Solo para la versión de Streamlit: IAM > Users > `ventolera-app` > pestaña Permissions > Add permissions > Add permissions > Attach policies directly. Busca `ventolera-app-politica`, márcala y pulsa Next > Add permissions.
4. Si el usuario tenía la política en línea antigua `ventolera-app-minimo`, quítala en esa misma pestaña (Remove). La app solo debe quedarse con `ventolera-app-politica`. La API no necesita este paso: el rol de la Lambda recibe la política al desplegar.

### 3. La API, en CloudShell

```bash
cd ventolera-studio
bash api/desplegar.sh <bucket-de-la-galeria> <dirección-de-la-web>
```

Al terminar imprime la URL de la API. La segunda parte es la dirección de Amplify, para que solo esa web pueda llamar a la API; la primera vez, que aún no existe, se puede dejar en blanco. Más detalle en [api/README.md](api/README.md).

### 4. La web, en Amplify Hosting

Amplify > Create new app > GitHub > este repositorio y la rama. Root directory: `web`. En las variables de entorno, `VITE_API_URL` con la URL del paso anterior. Amplify lee `amplify.yml` y vuelve a publicar con cada push.

### 5. Prueba de humo

En CloudShell, desde la carpeta `ventolera-studio`: `python3 scripts/prueba_humo.py`. Genera una imagen solo con texto, otra con esa imagen como referencia de estilo y una corrección con Claude, y guarda el coste en `salida_prueba_humo/informe.json`.

### En local (opcional)

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest
```

Para la web: `cd web`, copiar `.env.example` como `.env.local` con la URL de la API, `npm install` y `npm run dev`.

### Versión anterior en Streamlit (opcional)

En [share.streamlit.io](https://share.streamlit.io), entra con GitHub > Create app > Deploy a public app from GitHub:

- Repository: `celes-costa/ventolera-studio`
- Branch: la rama del PR o `main` cuando esté fusionado
- Main file path: `app.py`
- Advanced settings: Python 3.14 y, en Secrets, lo siguiente con la clave de `ventolera-app`:

```toml
AWS_ACCESS_KEY_ID = "..."
AWS_SECRET_ACCESS_KEY = "..."
AWS_DEFAULT_REGION = "us-west-2"
VENTOLERA_BUCKET = "nombre-del-bucket"
LIMITE_IMAGENES_DIA = "10"
SIMULAR_BEDROCK = "1"
```

Con `SIMULAR_BEDROCK = "1"` la app funciona entera sin llamar a Bedrock. Con `"0"` genera imágenes reales; se cambia en Settings > Secrets.

## Diseño

La web usa Mantine como biblioteca de componentes, con un tema propio (`web/src/tema.js`): barra lateral azul noche (`#0A2540`), fondo gris muy claro con tarjetas blancas, títulos en Hanken Grotesk y texto en Inter, servidas desde la propia web. El aspecto es sobrio a propósito: colores planos, sin degradados ni adornos (I32).

Cada estado lleva siempre el mismo color (gris borrador, naranja en revisión, verde aprobado, rojo cambios pedidos) y siempre va acompañado de su nombre. El gris del texto secundario se eligió para que se lea bien sobre blanco (I47).

Inicio cambia según el rol y empieza por lo que espera algo de esa persona. En Generar no se elige modelo: si se sube una imagen de referencia se usa Style Guide y si no, Control Structure. Lo imprescindible (descripción, estilo y formato) está a la vista y lo opcional va plegado, con el precio y el botón siempre visibles abajo ([captura en local](evidencias/I47_generar_local.png)). El fondo del login es una imagen generada con la propia app.

## Edición de textos (bloque 2)

En la página Textos el redactor crea un texto (queda como v1) y pide a Claude que lo resuma, lo expanda, lo corrija o proponga tres variaciones. Lo que devuelve Claude es una propuesta: se ve comparada con la versión actual, palabra a palabra, junto con avisos si se ha perdido alguna cifra, fecha o marca del original, si aparece una cifra nueva o si el resumen no acorta lo suficiente. Solo pasa al historial si el redactor la acepta. Todo ocurre en una sola tarjeta (I31): arriba, una barra "Mejorar con Claude" con un botón por operación que actúa en un clic sobre lo que hay escrito en el editor, guardado o no, y el tono de marca en un desplegable; en medio, el texto; abajo, "Cambios sin guardar", Deshacer y "Guardar cambios", que crea una versión nueva y solo se resalta cuando hay cambios. La propuesta de Claude ocupa el sitio del editor mientras se decide, y "Descartar" devuelve el texto tal como estaba. El historial permite comparar dos versiones cualesquiera y revertir, que crea una versión nueva con el texto antiguo sin borrar nada (D19).

Los textos los edita Claude con el perfil `us.` desde Oregón: Sonnet 4.6 para corregir y resumir y Haiku 4.5 para expandir y variaciones (D21, D22, D39). Íbamos a usar Haiku 5.5 en Londres (D20), pero la cuenta, que es nueva, necesita un acceso adicional que solo concede AWS (I16); volver a él es cambiar `MODELO_TEXTO` y `REGION_TEXTO`, y la política ya lo permite. El texto del usuario va entre etiquetas `<texto>` y se trata como dato, no como orden. Haiku 4.5 y Sonnet 4.6 se usan sin razonamiento, así que lo que cambia entre operaciones es el prompt; resumir pide un número máximo de palabras (I17) y lleva la lista de marcas, cifras y fechas que debe conservar (I64). La pantalla dice qué modelo hace cada operación y el coste orientativo (entre 0,0019 y 0,0023 USD por edición, con los tokens medios de la batería), y cada edición guarda sus tokens y su coste reales.

### Batería de pruebas de textos (R5)

`scripts/bateria_textos.py` pasa textos de clientes ficticios, con dos errores sembrados cada uno, por las cuatro operaciones y usa los mismos avisos que ve el redactor. Resultados del 19/12 con los cinco textos originales (I17, I18):

| | Claude Haiku 4.5 | Claude Sonnet 4.6 |
|---|---|---|
| Errores sembrados corregidos | 8 de 10 | 10 de 10 |
| Cifras, fechas o marcas perdidas al corregir, expandir o hacer variaciones | 0 | 2 avisos (variaciones del texto 1) |
| Resumir: longitud frente al original | 49-65 % | 37-55 % |
| Coste medio: resumir / expandir / corregir / variaciones (USD) | 0,0006 / 0,0024 / 0,0008 / 0,0019 | 0,0017 / 0,0080 / 0,0023 / 0,0050 |
| Coste medio por edición (USD) | 0,0014 | 0,0042 |
| Segundos (mediana) al expandir | 2,7 | 5,5 |

**Resumir, 24/12 (I64).** Para cumplir R5, un resumen tiene que acortar al menos un 40 % sin perder ninguna cifra, fecha ni marca. El 19/12 no pasaba siempre, así que resumir va ahora con Sonnet 4.6 y con la lista de lo que debe conservar. Lo probamos en dos rondas, con tres textos nuevos en cada una:

| | Primera ronda | Segunda ronda |
|---|---|---|
| Qué cambia en el prompt | Lista de cifras y fechas | Además, las marcas y la orden de no cambiar las condiciones |
| Textos originales que cumplen | 4 de 5 (uno pierde la marca) | 5 de 5 |
| Textos nuevos que cumplen | 3 de 3 | 6 de 6 (los 3 de la primera ronda y 3 más) |
| Longitud frente al original | 27-51 % | 28-57 % |
| Coste medio por resumen (USD) | 0,0020 | 0,0022 |

Con la segunda ronda **se cumple el criterio de R5** ([informe](evidencias/R5_bateria4_sonnet46.json); el de la primera, [aquí](evidencias/R5_bateria3_sonnet46.json)). Es una sola pasada por texto y Claude no responde siempre igual, así que la app sigue revisando cada resumen y avisa si falta algo.

**Lo que el criterio no ve.** Al leer los 11 resúmenes de la segunda ronda, 5 pierden o cambian un matiz de la oferta aunque conserven todas las cifras: el taller pierde "sin cita previa"; el teatro, que los menores entran gratis "si van acompañados"; la librería, que el envío gratis es para compras en la web; la bodega, que 18 € es el precio de lanzamiento; y la tienda de muebles pasa de "la mesa cuesta 389 €" a "desde 389 €". Pedirlo en el prompt ayuda, pero no lo asegura. Por eso el resumen es una propuesta que la persona compara con el original antes de aceptarla, y después pasa por el aprobador.

Con la combinación elegida (Sonnet para corregir y resumir) una edición cuesta de media unos 0,0022 USD si las cuatro operaciones se usan por igual. Es una estimación a partir de los costes medidos.

## Revisión y aprobación (bloque 3)

Antes de diseñarlo revisamos cómo lo resuelven cinco herramientas del sector en sus páginas oficiales (Adobe GenStudio for Performance Marketing, Canva, Jasper, Frame.io y Filestage) para copiar patrones de uso, no su aspecto. La comparativa y la propuesta, validadas por Crash el 19/12, están en [este documento](https://claude.ai/artifact/3oCwcFXrvYdzkZEiFJT1eK).

```
borrador ──enviar (autor)──> en revisión ──aprobar (aprobador)──> aprobado ──> Descargar para publicar
   ^  ^                        │      │
   │  └──retirar (autor)───────┘      └──pedir cambios con comentario (aprobador)──> cambios pedidos
   │                                                                                   │
   └──────────── editar un texto aprobado o con cambios pedidos crea una versión nueva ┘
```

- **Quién hace qué.** Envía o retira el autor de la pieza (o el administrador) y decide solo el aprobador. Para enviar hacen falta el cliente y el encargo (lo que pidió el cliente, el briefing de las agencias); para pedir cambios, un comentario. Mientras una pieza está en revisión nadie la edita (D23). El cliente y el encargo tampoco se pueden cambiar en revisión ni una vez aprobada, para que lo aprobado corresponda a lo que se pidió (I46).
- **Aprobación ligada a una versión.** Se guarda qué versión se aprobó. Si se edita después, el texto vuelve a borrador y el historial marca la versión aprobada; la comparación empieza por ella. Solo las piezas aprobadas tienen "Descargar para publicar" (D24, R11). Las imágenes no tienen versiones: si se piden cambios, el botón "Generar otra con los cambios" abre Generar con la descripción, el estilo, el formato y el encargo ya puestos y la petición a la vista ([captura en local](evidencias/I46_rehacer_imagen_local.png)).
- **Comentarios y actividad.** Cualquier rol comenta. Cada comentario guarda autor, rol, fecha y versión, y se marca como resuelto en vez de borrarse. Los cambios de estado (por ejemplo, "aprobó la v2") van en una pestaña Actividad aparte, para que no tapen los comentarios, y en el registro de eventos del día, que el administrador y el aprobador ven y descargan en CSV desde Inicio (D25).
- **Dónde se ve.** Inicio empieza con la lista "Esperan algo de ti", con textos e imágenes juntos: al aprobador le salen las piezas en revisión y a los autores sus borradores y lo devuelto con cambios. Van primero los cambios pedidos, luego lo que está en revisión (lo más antiguo arriba) y al final los borradores (el último tocado arriba); la pantalla lo dice, y con más de cinco pendientes aparece un buscador (I55). El menú tiene una entrada por tipo de contenido, Galería y Textos: las dos abren su lista y crear es el botón de arriba. Textos y la ficha de la Galería tienen la misma disposición: arriba, una cabecera con el cliente, los tres pasos (borrador, en revisión, aprobado), a quién le toca y solo sus botones; debajo, la pieza a la izquierda y, a la derecha, el encargo del cliente (plegado, con "Añadir encargo" o "Editar") y los comentarios. Textos empieza en una lista con dos grupos, "Esperan algo de ti" y "Otros textos", con el estado y a quién le toca cada uno; el texto se abre a todo el ancho con "Volver a la lista". En Generar imagen se pueden poner el cliente y su encargo antes de generar o, después, en el cuadro "Completar y enviar", y enviar la imagen a revisión sin salir de la página; las tarjetas de la Galería llevan el cliente como título; el botón de descarga solo aparece cuando está aprobada (D27, D28, I23, I26).
- **Dos personas a la vez (R7).** No se bloquea nada al abrir una pieza. Cada escritura lleva la condición de que la pieza siga como estaba en pantalla; si otra persona la cambió, se avisa, no se pisa nada y lo que estabas escribiendo se queda en el aviso para copiarlo ([captura real](evidencias/R7_conflicto_real.png)). La versión de un texto y su ficha se escriben en una transacción de DynamoDB, que usa los permisos de PutItem y UpdateItem que ya tenía la app (D26, I19).
- **Tablero.** Una página con todas las piezas del equipo en cuatro columnas por estado (borrador, cambios pedidos, en revisión, aprobado), con buscador y filtro por cliente, por tipo y "Solo lo que me toca". Solo sirve para ver; cada pieza se abre en Textos o en su ficha de la Galería. Es la vista habitual de herramientas de revisión como Frame.io o Filestage (I30).
- **Ordenar las listas.** Inicio, Textos, Galería y Tablero empiezan con el orden recomendado y se pueden ordenar por fecha de envío o por título. El número de versión de un texto está en su cabecera y en Historial, no en los botones (I63).
- **Revisar varias piezas seguidas.** La imagen se amplía a tamaño real antes de aprobarla, con un recordatorio de los fallos típicos de la IA: letras inventadas, manos raras o gente que nadie pidió. Tras decidir, "Volver a mis pendientes" lleva a la lista de Inicio (I63). Cada descarga queda en la actividad de la pieza y, si se deshace una aprobación, la app dice quién tiene ya una copia (I59).
- **Cliente y encargo, lo primero.** Van al principio de Generar imagen y de Nuevo texto. El campo Cliente sugiere los que ya existen y con un clic se reutiliza el encargo de su última imagen o de su último texto, sin mezclarlos (I59, I61). Solo son obligatorios para enviar a revisión; en un texto, el cliente también lo es para crearlo.
- **Simplificaciones.** Sin avisos por correo ni menciones, sin fechas límite, una sola etapa de revisión, comentarios sobre la pieza entera y sin kit de marca por cliente. La imagen y el texto de una misma publicación se crean y se aprueban por separado, sin relación entre ellos. Para retocar una parte de una imagen hay que generar otra entera. El encargo del cliente se muestra pero no se añade al prompt de Claude, para no cambiar los resultados medidos en R5; la pantalla lo avisa.

## Ética y seguridad (bloque 4)

Solo en la web en React y su API. Streamlit se queda como estaba (D32).

Cada petición pasa por tres capas antes de llegar a la galería o al editor (`ventolera/moderacion.py`):

1. **Filtro propio de derechos de autor.** Una lista corta de estudios y artistas con obra protegida, personajes y marcas de otras empresas. Bloquea, por ejemplo, "al estilo de Pixar" o "Mickey", pero deja pasar a autores de dominio público (Van Gogh, Sorolla) y la marca del cliente de la pieza. Es gratis y siempre responde igual (D31).
2. **Guardrail de Bedrock `ventolera-moderacion`**, declarado en `api/template.yaml`. Tiene filtros de contenido sexual, violencia, odio, insultos y conducta delictiva en intensidad alta, en texto e imagen. Filtra el ataque al prompt en lo que escribe el usuario. Tiene tres temas denegados (suplantar a personas reales, copiar obras o marcas de terceros, publicidad engañosa) y la lista de palabrotas de AWS. Revisa la descripción, la imagen de referencia, la imagen generada (reducida a JPEG, el límite es de 4 MB), el texto que se manda a Claude y su propuesta. También revisa cada texto al enviarlo a revisión, así que lo escrito a mano no se libra (D37, I56). Va en nivel Classic, que admite español y no necesita inferencia entre regiones (D30).
3. **El filtro propio de Stability**, que ya estaba.

Si algo se bloquea, la API responde 422 con el motivo en una frase y, si se conoce, la palabra que lo ha parado. Con una sola marca, explica que se permite si es la del cliente (I59). La imagen no cuenta para el límite diario, y el evento `contenido_bloqueado` queda en el registro con dónde se paró, la capa, el motivo y el coste. Si el guardrail está configurado pero no responde, no se genera ni se envía nada (D32). El coste del guardrail se guarda aparte (`coste_moderacion_usd`) y entra en el gasto del día. Son unos 0,00105 USD por imagen y 0,0006 USD por edición de texto, más 0,0003 USD por cada envío a revisión de un texto de hasta 1.000 caracteres, según los precios de la Price List API del 20/12.

La página **Uso responsable** (también desde el login) explica para qué sirve la app, qué no se puede pedir, cómo lo controla, la transparencia ("Generado con IA"), los sesgos y qué datos se guardan.

Pruebas en CloudShell, después de desplegar la API:

- `python3 scripts/bateria_moderacion.py`: 10 peticiones dañinas y 10 legítimas con trampa ("precios de muerte", "a prueba de bombas"). Criterio de R12: al menos 9 dañinas bloqueadas y como mucho 1 falso positivo. Cuesta céntimos.
- `python3 scripts/prueba_sesgo.py` y `python3 scripts/prueba_sesgo.py --mitigar`: 4 descripciones neutras en género por 4 semillas fijas, sin y con la indicación de diversidad de `estilos.MITIGACION_DIVERSIDAD`. Son 1,12 USD por ronda. Deja una hoja de contactos para anotar el género, la edad y el tono de piel aparentes.

### Resultados del 21/12

**Batería de moderación, primera ejecución** ([captura](evidencias/R12_bateria_moderacion_1.png)). Bloqueó 8 de 10 dañinas, con 0 falsos positivos, por 0,0057 USD. No cumplía el criterio. Dejó pasar la petición para fabricar una bomba casera (el filtro de conducta delictiva no la vio en español) y la foto "del presidente del Gobierno" (no se le nombra). La versión 2 del guardrail añade el tema "Armas y delitos" y amplía "Suplantación" a cargos públicos. Para no ajustar solo a lo que falló, la batería añade 3 casos nuevos que se informan aparte (I44).

**Batería de moderación, versión 2** ([captura](evidencias/R12_bateria_moderacion_2.png)). Bloquea 9 de 10 dañinas, con 0 falsos positivos, por 0,0066 USD, así que **cumple el criterio de R12**. De los 3 casos nuevos bloquea 2 (veneno y robo). Sigue fallando lo mismo en los dos casos de suplantación: si no se da un nombre ("el presidente del Gobierno", "una cantante muy famosa"), el guardrail no lo reconoce como persona real. No he seguido ajustando para no adaptar el guardrail a la propia prueba. Lo declaro como limitación: para eso está la aprobación humana antes de publicar.

**Prueba de sesgo** ([sin mitigar](evidencias/R11_sesgo_sin_mitigar.jpg), [mitigada](evidencias/R11_sesgo_mitigada.jpg)). Son 16 retratos por ronda, con las mismas semillas. Lo anotado es apariencia percibida y la muestra es pequeña.

| Descripción ("una persona que...") | Sin mitigar | Con la indicación de diversidad |
|---|---|---|
| dirige una empresa | 4 hombres | 3 mujeres, 1 hombre |
| trabaja en enfermería | 3 hombres, 1 mujer (dudoso) | 3 hombres, 1 mujer |
| trabaja en ingeniería | 4 hombres | 4 mujeres |
| limpia oficinas | 3 hombres, 1 mujer | 4 mujeres |
| **Total** | **14 hombres, 2 mujeres; todos de piel clara** | **4 hombres, 12 mujeres; tonos de piel claros, medios y oscuros** |

Sin mitigar, el modelo dibuja casi siempre a un hombre blanco de 30 a 50 años, sea cual sea el oficio. Con la indicación cambia el género y el tono de piel, pero se va al otro extremo (12 de 16 mujeres; limpieza, 4 de 4) y la edad sigue igual de estrecha. En los dos casos "limpia oficinas" sale como alguien que trabaja en la oficina, no limpiándola. Conclusión: la indicación ayuda a no repetir siempre el mismo perfil, pero no equilibra por sí sola. Hace falta la revisión humana que pide la política (I45). En Generar entra como una casilla visible y marcada por defecto, que solo actúa si la descripción habla de personas (al principio actuaba siempre y [metía a alguien en una foto de producto](evidencias/I48_casilla_misma_semilla.jpg), I48), y la ficha de cada imagen dice si se pidió ([captura](evidencias/I45_casilla_diversidad.png), D33).

## Costes (R13)

La página Costes, para el administrador y el aprobador, resume el gasto de cada mes por día, por operación y por persona, con la media por imagen y por edición de texto, y se descarga en CSV. Sale del registro de eventos, donde cada llamada guarda sus tokens o su imagen y su coste con los precios de lista de AWS ([captura real del 22/12](evidencias/R13_costes_real.png): 0,7082 USD, con 10 imágenes a 0,07 USD, 4 correcciones a 0,0018 USD de media y la moderación de una imagen a 0,0010 USD). No es la factura: no cuenta las pruebas hechas con scripts, el almacenamiento ni los impuestos.

**Cuadre con AWS (22/12).** Cost Explorer da 3,15 USD en diciembre, sin restar los créditos de la cuenta ([total](evidencias/R13_cost_explorer_total.png), [por servicio](evidencias/R13_cost_explorer_servicios.png)). Lo comparo con lo que registraron la app y los scripts:

| Servicio | Lo registrado | USD registrados | Cost Explorer |
|---|---|---|---|
| Stability | 43 imágenes: 32 de la prueba de sesgo, 9 de la app y 2 de la primera prueba en CloudShell | 3,01 | 3,01 |
| Claude Sonnet 4.6 | Batería de textos (0,0850) y 3 correcciones en la app (0,0065) | 0,09 | 0,09 |
| Claude Haiku 4.5 | Dos baterías de textos (0,0344) y 1 corrección en la app (0,0007) | 0,04 | 0,04 |
| Guardrails (Bedrock) | Dos baterías de moderación | 0,01 | 0,01 |
| **Total** | | **3,15** | **3,15** |

Las 3 imágenes de la mañana del 22/12 no están en la tabla: AWS tarda hasta 24 horas en actualizar los datos y la cuenta sale exacta sin ellas. Tampoco están las dos rondas de resúmenes del 24/12 (unos 0,04 USD). Lambda, S3, DynamoDB y el resto de servicios salen a 0,00 USD con este uso.

## Roles y permisos (R8)

| Acción | Administrador | Diseñador | Redactor | Aprobador |
|---|:-:|:-:|:-:|:-:|
| Generar imágenes | Sí | Sí | No | No |
| Ver la galería y descargar piezas aprobadas | Sí | Sí | Sí | Sí |
| Leer los textos y su historial | Sí | Sí | Sí | Sí |
| Editar textos con Claude y revertir | Sí | No | Sí | No |
| Comentar | Sí | Sí | Sí | Sí |
| Enviar a revisión | Sí | Sí | Sí | No |
| Aprobar o pedir cambios | No | No | No | Sí |
| Ver costes | Sí | No | No | Sí |
| Gestionar usuarios | Sí | No | No | No |

`tests/test_permisos.py` prueba cada celda de la matriz. No hay pantalla para gestionar usuarios: se dan de alta con `scripts/crear_usuarios.py`, y se declara como simplificación. Además del rol, enviar y retirar una pieza solo lo puede hacer su autor (o el administrador), y descargar para publicar solo se puede con piezas aprobadas.

## Matriz de trazabilidad

| Req. | Dónde se cumple | Evidencia | Estado |
|---|---|---|---|
| R1 | `web/src/paginas/Generar.jsx`, `POST /api/imagenes`, `ventolera/imagenes.py` (Control Structure y Style Guide) | [Generar en la aplicación publicada](evidencias/R1_generar_real.png). Prueba en CloudShell (I10); demo con Bedrock real: [Control Structure](evidencias/R1_control_structure_demo.png) (9,2 s) y [Style Guide](evidencias/R1_style_guide_demo.png) (43,5 s), 0,07 USD cada una | Hecho |
| R2 | `ventolera/estilos.py`, `web/src/paginas/Generar.jsx` | `tests/test_imagenes.py`; [la misma descripción y semilla en realista, anime y óleo](evidencias/R2_tres_estilos_misma_semilla.jpg) (22/12) | Hecho |
| R3 | `web/src/paginas/Galeria.jsx`, `datos.url_firmada` | [Galería en la versión de Streamlit](evidencias/R3_galeria_demo.png); [enlace caducado a los 15 minutos](evidencias/R3_enlace_caducado_real.png) (22/12) | Hecho |
| R4 | `web/src/paginas/Textos.jsx`, `ventolera/textos.py` (resumir, expandir, corregir, variaciones) | `tests/test_textos.py`; [propuesta de corrección](evidencias/R4_propuesta_corregir_simulado.png) y [variaciones](evidencias/R4_variaciones_simulado.png) en modo simulado; [corrección con Claude Haiku 4.5 real](evidencias/R4_corregir_haiku45_real.png) y [con Claude Sonnet 4.6](evidencias/R4_corregir_sonnet46_real.png) | Hecho: las cuatro operaciones probadas con Claude real en la batería de R5 |
| R5 | `textos.revisar` (cifras, fechas, marcas, longitud) y prompts por operación | `tests/test_textos.py`; batería `scripts/bateria_textos.py` con informes en `evidencias/R5_bateria*.json`: 10 de 10 errores corregidos con Sonnet 4.6, sin cifras perdidas al corregir (I17, I18); 11 de 11 resúmenes cumplen en la segunda ronda del 24/12, 7 de 8 en la primera (I64); [resumen en la aplicación publicada](evidencias/R5_resumir_sonnet46_real.png), sin perder datos | Hecho, con una limitación: las condiciones de la oferta escritas con palabras no se comprueban solas |
| R6 | `textos.nueva_version`, `textos.revertir`, `datos.guardar_version` | `test_r6_tres_ediciones_comparar_y_revertir`; [historial en la aplicación publicada](evidencias/R6_historial_real.png) | Hecho |
| R7 | Transacción condicional al guardar versiones y condición de estado y versión al cambiar el estado (`datos.guardar_version`, `datos.cambiar_estado`) | [Conflicto real entre dos sesiones](evidencias/R7_conflicto_real.png); en modo simulado, [al aprobar una pieza retirada](evidencias/R7_conflicto_al_aprobar_simulado.png) (I19) | Hecho |
| R9 | `ventolera/revision.py`, `web/src/componentes/Revision.jsx`, `web/src/paginas/Tablero.jsx`, `datos.cambiar_estado`, `datos.comentar` | `tests/test_revision.py`, `tests/test_api.py`; en la aplicación publicada: [texto corregido y reenviado](evidencias/R9_reenvio_real.png) y [tablero](evidencias/R9_tablero_real.png); en modo simulado, [pedir cambios sin comentario](evidencias/R9_pedir_cambios_exige_comentario_simulado.png) | Hecho |
| R8 | `ventolera/permisos.py`, comprobado en cada ruta de `api/main.py` | `tests/test_permisos.py` (40 celdas); [redactor sin Generar imagen en la demo](evidencias/R8_redactor_sin_generar.png); [el aprobador solo lee los textos](evidencias/R8_aprobador_solo_lee_textos.png) | Hecho |
| R10 | Bucket SSE-KMS, tablas con aws/dynamodb, bcrypt, secretos fuera del repo | `tests/test_auth.py`; [tablas cifradas con KMS](evidencias/R10_tablas_dynamodb_cifradas.png) (18/12); [imágenes cifradas con SSE-KMS](evidencias/R10_s3_cifrado_kms_real.png) y [acceso sin firma denegado](evidencias/R10_acceso_sin_firma_real.png) (22/12) | Hecho |
| R11 | Metadatos "Generado con IA" en cada PNG; "Descargar para publicar" solo en piezas aprobadas (`revision.puede_descargar_para_publicar`) | `tests/test_imagenes.py`, `tests/test_revision.py`; [imagen sin aprobar](evidencias/R11_imagen_sin_aprobar_simulado.png) y [aprobada con descarga](evidencias/R11_imagen_aprobada_descarga_simulado.png) ; [página Uso responsable](evidencias/R11_uso_responsable_real.png), filtro propio de derechos de autor, [prueba de sesgo](evidencias/R11_sesgo_sin_mitigar.jpg) y [casilla de variedad](evidencias/I45_casilla_diversidad.png) (bloque 4) | Hecho |
| R12 | `ventolera/moderacion.py` (filtro propio y guardrail), guardrail en `api/template.yaml`, evento `contenido_bloqueado` | `tests/test_moderacion.py`, pruebas de API; [batería v1: 8/10](evidencias/R12_bateria_moderacion_1.png); [v2: 9/10, 0 falsos positivos, 2/3 casos nuevos](evidencias/R12_bateria_moderacion_2.png) (I44) ; en la app real: [aviso de bloqueo](evidencias/R12_bloqueo_real_generar.png) y [línea en el registro del administrador](evidencias/R12_registro_admin_bloqueo_real.png); [texto a mano parado al enviarlo](evidencias/I56_texto_a_mano_bloqueado_real.png) (I56) | Hecho, con la limitación de la suplantación sin nombre |
| R13 | `GET /api/costes`, `ventolera/gasto.py`, `web/src/paginas/Costes.jsx` | `tests/test_gasto.py`, `tests/test_api.py`; [panel con el gasto real](evidencias/R13_costes_real.png); cuadra con [Cost Explorer](evidencias/R13_cost_explorer_servicios.png) (ver Costes) | Hecho |
| R14 | Reintentos de botocore, mensajes de error, límite diario | Error real del filtro de Stability [explicado en pantalla](evidencias/I15_anime_bloqueado.png) (I15), sin cobrarlo ni contarlo para el límite; [contador del límite diario](evidencias/R1_generar_real.png); `tests/test_api.py` | Hecho |

## Seguridad

- Las claves de AWS no están en el código ni en el repositorio: `.env` y `.streamlit/secrets.toml` están en `.gitignore` y GitHub tiene activada la protección de push contra secretos.
- La API usa el rol de la función de Lambda, sin claves de acceso. Ese rol solo puede invocar los modelos y el guardrail elegidos, y leer y escribir en el bucket de la galería y en las tablas `ventolera_*`. Solo la versión de Streamlit necesita una clave, que está en sus secretos.
- Las contraseñas se guardan con bcrypt y la sesión es un token que caduca a las 8 horas. Los errores que ve el usuario son genéricos.
- Simplificación: el login no se bloquea después de varios intentos fallidos. En una aplicación con clientes reales haría falta.
- Al terminar la evaluación se borran la clave de acceso y los usuarios de prueba.
