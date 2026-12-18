# Registro de iteraciones

Problemas que encontramos, por qué pasaron, cómo los resolvimos y dónde está la evidencia. Se apunta el mismo día. De aquí sale la tabla del apartado 2.4 de la memoria.

| # | Fecha | Problema | Causa | Solución | Evidencia |
|---|---|---|---|---|---|
| I1 | 18/12/2026 | La primera llamada a Bedrock devuelve AccessDenied | La cuenta de AWS es nueva y Amazon todavía la está verificando | Seguimos programando con el modo simulado (D6). Repetir la prueba de humo cuando termine la verificación | Mensaje de la consola, pendiente de captura |
| I2 | 18/12/2026 | La idea inicial era subir la temperatura para generar variaciones de texto | Claude Haiku 5.5 no acepta valores de temperatura, top_p ni top_k distintos de los predeterminados y razona por defecto (documentación de Anthropic) | Las variaciones se pedirán en el prompt y el esfuerzo de razonamiento al mínimo. Se comprueba en la prueba de humo | Pendiente: `scripts/prueba_humo.py` |
| I3 | 18/12/2026 | Al recargar la página en el navegador se vuelve a pedir el usuario y la contraseña | Streamlit guarda la sesión por conexión: una recarga abre una sesión nueva | Lo aceptamos en el prototipo y se explica en la demo. Mantener la sesión exigiría una cookie firmada o un proveedor de identidad (paso a producción) | Prueba en el navegador del 18/12 |
| I4 | 18/12/2026 | En las pruebas locales la app intentaba conectarse a `data.streamlit.io` | Streamlit envía estadísticas de uso por defecto | `gatherUsageStats = false` en `.streamlit/config.toml`: la app no manda datos a terceros que no sean AWS | Commit del bloque 1 |
| I5 | 18/12/2026 | Los títulos de la galería se cortaban a mitad de palabra | Recortaba la descripción a 80 caracteres sin mirar los espacios | Recorte por palabras completas con puntos suspensivos | Captura de la galería |
| I6 | 18/12/2026 | En CloudShell, `pip3 install --user bcrypt` falla: "User site-packages are not visible in this virtualenv" | El Python de CloudShell corre dentro de un entorno virtual, donde `--user` no se admite | Instalar con `pip3 install bcrypt` y corregir el README | Captura del error en CloudShell |
| I7 | 18/12/2026 | En la demo desplegada la miniatura de la galería sale rota, aunque la ficha (autor, fecha, estado) está bien | boto3 firmaba las URL con el endpoint genérico `bucket.s3.amazonaws.com`. Para un bucket recién creado fuera de us-east-1 ese endpoint responde con una redirección 307 a Oregón, y la URL firmada deja de ser válida | Cliente de S3 con el endpoint regional `s3.us-west-2.amazonaws.com`. Comprobado con `curl`: el genérico devuelve 307 y el regional responde directamente | Captura de la galería rota y de la corregida |
| I8 | 18/12/2026 | Con semilla 0 el resultado decía "semilla 1234", que parecía un fallo | El modo simulado usaba una semilla fija y la pantalla no explicaba que 0 es "al azar" | El modo simulado elige una semilla al azar, como el modelo; la etiqueta dice "0 = al azar", el resultado indica "(elegida al azar)" y hay un botón "Usar esta semilla" para repetirla | Captura de Generar imagen |
| I9 | 18/12/2026 | Crash ve la app "poco moderna y profesional" | Mucho blanco sin jerarquía, opciones escondidas en desplegables, galería con más texto que imagen e imágenes simuladas grises que parecían rotas | Auditoría por pantalla y rediseño (D17), con capturas de antes y después; la imagen simulada pasa a ser un degradado que depende de la semilla | Capturas antes y después de acceso, inicio, generar y galería |

## Pruebas pendientes del bloque 1

- Prueba de humo con los dos modelos de imagen cuando Bedrock dé acceso (R1).
- Tríptico: misma descripción y semilla con anime, pintura al óleo y fotografía realista (R2).
- Descripción en español frente a la misma en inglés, para decidir si hace falta traducir (D4).
- URL de descarga caducada pasados 15 minutos y acceso sin firma con respuesta 403 (R3, R10).
- Saber si Bedrock cobra una imagen que bloquea el filtro de Stability (para los costes de AI First).
