# Registro de decisiones

Cada decisión con las alternativas que descartamos y el motivo. Se escribe el mismo día en que se toma. Las decisiones de arquitectura de partida vienen del plan de trabajo validado el 18/12/2026.

| # | Fecha | Decisión | Alternativas descartadas | Motivo |
|---|---|---|---|---|
| D1 | 18/12/2026 | Streamlit en Community Cloud + boto3 contra Amazon Bedrock en us-west-2 | React con API Gateway y Lambda; App Runner con Cognito | Todo en Python y demo con un enlace, como en el caso 1. Lo demás añade coste fijo y trabajo que no aporta a la rúbrica |
| D2 | 18/12/2026 | Dos modelos de imagen: Stable Image Core (por defecto, 0,04 USD) y Stable Diffusion 3.5 Large (0,08 USD) | Solo Core; Stable Image Ultra (0,14 USD) | El enunciado nombra Stable Diffusion; con los dos se puede comparar rapidez, calidad y coste con datos propios |
| D3 | 18/12/2026 | Estilos como plantillas de prompt (sufijo + prompt negativo) | Parámetro `style_preset` | La API de Stable Image Core en Bedrock no documenta `style_preset`; las plantillas funcionan igual en los dos modelos |
| D4 | 18/12/2026 | Plantillas de estilo en inglés y descripción del usuario tal cual | Traducir la descripción con Claude antes de generar | Los modelos de Stability rinden mejor en inglés, pero traducir añade una llamada y coste. Primero mediremos si hace falta (ver ITERACIONES.md) |
| D5 | 18/12/2026 | Bedrock solo se llama dentro del envío de un formulario y el resultado se guarda en `st.session_state` | Llamar al cambiar cualquier control | Streamlit vuelve a ejecutar la página con cada clic y repetiría llamadas de pago |
| D6 | 18/12/2026 | Modo simulado (`SIMULAR_BEDROCK=1`) que dibuja una imagen de prueba; S3 y DynamoDB siguen siendo reales | Esperar a que AWS verifique la cuenta; simular también S3 y DynamoDB | Permite probar pantallas, permisos y galería sin gastar mientras Bedrock da AccessDenied. En la demo está siempre desactivado |
| D7 | 18/12/2026 | Login propio con bcrypt y usuarios dados de alta por script | Amazon Cognito; `st.login` con OpenID Connect | Para cuatro usuarios de prueba Cognito no aporta evidencia nueva. Queda como paso a producción |
| D8 | 18/12/2026 | El permiso se comprueba en la página y otra vez en la función que guarda | Solo ocultar las páginas del menú | R8 pide que el permiso no dependa de un botón oculto |
| D9 | 18/12/2026 | Límite diario de 10 imágenes por usuario, contado en la tabla de eventos con el día de Madrid | Sin límite; límite solo en la sesión | La demo es accesible con credenciales de prueba y cada imagen cuesta dinero. Un límite en la sesión se salta recargando la página |
| D10 | 18/12/2026 | Reintentos de botocore en modo `standard` (4 intentos con espera creciente) y mensaje claro si se agotan | Bucle de reintentos propio | Lo trae boto3 y cubre los errores de cuota (R15) sin código extra |
| D11 | 18/12/2026 | Descarga e imágenes de la galería con URL prefirmadas de 15 minutos; la URL para ver se reutiliza 10 minutos | Pasar los bytes de cada imagen por el servidor de Streamlit | El bucket sigue privado y el servidor no carga con las imágenes. Reutilizar la URL evita que el navegador descargue la imagen otra vez en cada clic |
| D12 | 18/12/2026 | La galería lee los activos con `Scan` filtrando por tipo | Índice secundario por tipo y fecha | Con unos cientos de piezas un Scan cuesta casi nada. Con miles haría falta el índice |
| D13 | 18/12/2026 | Metadatos "Generado con IA" dentro de cada PNG y en el objeto de S3 | Marca de agua invisible o credenciales C2PA | Es la parte sencilla de la etiqueta de R11. C2PA queda documentado como mejora |
| D14 | 18/12/2026 | El navegador solo muestra errores genéricos (`showErrorDetails = "none"`) y el texto de los usuarios se escapa antes de mostrarlo | Mostrar el error completo | Un error completo puede enseñar rutas o datos internos; un prompt con Markdown podría meter enlaces o imágenes externas en la galería |
