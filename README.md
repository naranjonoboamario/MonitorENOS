# Ecuador ENOS — Monitor 2.0

Aplicación web Python 3.12 sin dependencias externas. Sustituye el monitor electoral, conserva Docker y la variable DASHBOARD_USERS. No se han cargado noticias de demostración.

## Actualizar el servicio existente de Render
1. Descomprime el ZIP. En el repositorio GitHub usado por Render, sube y reemplaza los cinco archivos del nivel principal (app.py, index.html, sources.json, Dockerfile, README.md), conservando una copia del proyecto anterior si la necesitas. Haz Commit changes. Para conservar separados ambos monitores, crea un repositorio nuevo y un servicio independiente.
2. En Render, abre el Web Service, entra a Environment y conserva DASHBOARD_USERS. El formato es JSON, por ejemplo {"operador":"CLAVE-PRIVADA-ALEATORIA-DE-20-CARACTERES"}. No uses la clave ilustrativa; crea contraseñas únicas de al menos 12 caracteres, preferiblemente ASCII y aleatorias. No las subas a GitHub. El código admite UTF-8 y compara bytes de forma segura.
3. Runtime Docker, rama main (o la que uses), Root Directory vacío, Dockerfile ./Dockerfile, Docker Command vacío. Usa instancia Free para la prueba.
4. En Settings, si aparece Health Check Path, utiliza /health (solo expone estado y versión, no datos). Guarda los cambios.
5. Manual Deploy > Deploy latest commit. Espera Live y revisa Logs: ENOS monitor 2.0.0 | N canales configurados.
6. Abre la URL HTTPS en incógnito e ingresa con tus usuarios. La primera carga es progresiva y puede tardar varios minutos. Comprueba Salud de la recopilación y el reloj. Comparte únicamente la URL HTTPS y las credenciales individuales por separado.
7. Si haces un servicio nuevo, crea el repositorio privado en GitHub, sube los cinco archivos, en Render selecciona New > Web Service, conecta dicho repositorio, establece Docker/Free y añade DASHBOARD_USERS antes de desplegar.

## Redes sociales
Sin variables adicionales, el monitor intenta búsquedas públicas indexadas en Google News, consultas públicas de Bluesky y un RSS de búsqueda Reddit. Los buscadores de noticias no indexan sistemáticamente publicaciones sociales; las plataformas pueden rechazar el acceso. Los enlaces directos son revisión manual, no automatización. Se pueden incorporar registros manuales con enlaces públicos y provincia (sin nombres, domicilios ni datos personales de víctimas). No se conecta a chats privados, no se eluden bloqueos ni se obtienen reportes de WhatsApp o Telegram privados. No se recopilan videos, fotos ni perfiles. Los reportes quedan como no verificados. No es un canal de denuncia pública ni de emergencias.

Opcional en Render > Environment:
- X_BEARER_TOKEN: token de la API oficial de X con autorización de búsqueda reciente. Se consulta aproximadamente cada 15 minutos cuando está activo. Según el plan de tu cuenta puede tener costos, límites o no estar habilitado.
- YOUTUBE_API_KEY: clave de YouTube Data API v3 con permiso de búsqueda; una consulta por hora cuando está activo (sujeta a cuotas). Los videos incluyen medios y usuarios, sin clasificación de identidad automática.
- EXTRA_FEEDS: array JSON de RSS o Atom administrados por el propietario. Ejemplo de formato: [{"name":"Mi medio local","url":"https://dominio-del-medio/feed/","kind":"local"}]. Solo añade feeds legítimos y autorizados. No se deben añadir URLs internas o privadas.
No se necesita ninguna de las claves opcionales para iniciar. Si se añaden, verifica plan y cuota antes de activar; el monitor no calcula cargos. Los errores de canales son visibles, sin exponer los secretos.

## Operación y alcance
Búsquedas por 24 provincias y por grupos de dominios nacionales, locales, comunitarios, oficiales e internacionales. Los dominios son objetivos de búsqueda; no son feeds directos certificados. Los canales directos candidatos están explícitamente identificados como tales. El RSS de alertas CAP de INAMHI está registrado por la OMM; su disponibilidad debe comprobarse en Render. Los nombres y términos territoriales son heurísticos; los resultados pueden incluir falsos positivos o pasar por alto eventos. Una alerta hidrometeorológica no implica necesariamente causalidad ENOS. Distinción por fuente, no veracidad; fuentes sociales siempre pendientes de corroboración. No hay navegación automática de enlaces de blogs en vivo ni monitoreo directo de Facebook, Instagram, Threads o TikTok. No se puede afirmar cobertura exhaustiva.
El servidor trabaja por lotes de hasta 12 búsquedas con seis trabajadores en paralelo y cadencias objetivo de 90–600 s (X/YouTube más largas); la UI consulta cada 15 s. Los intervalos efectivos pueden ser mayores. Se retienen hasta 3000 noticias y 500 reportes manuales durante 7 días en memoria: los reinicios eliminan el contenido, los reportes manuales no se recuperan. El contador mide publicaciones, no incidentes ni cifras oficiales. Free Render se suspende tras 15 minutos sin tráfico y puede reiniciar servicios. Mantén la pantalla activa durante el ejercicio. Para vigilancia permanente considera hosting sin suspensión y almacenamiento persistente.
HTTP Basic sobre HTTPS, con /health público sin información privada. No incluye MFA, auditoría individual, moderación o limitación de intentos; no uses contraseñas reutilizadas. Para revocar usuarios actualiza DASHBOARD_USERS y redespliega. No expongas el puerto HTTP directamente a Internet.

## Prueba local
Desde la carpeta, con Python 3.12:
  export DASHBOARD_USERS='{"operador":"REEMPLAZA-POR-CONTRASENA-UNICA"}'
  python3 app.py
Abre http://localhost:8080 (solo local). En Windows PowerShell usa $env:DASHBOARD_USERS='...' y python app.py.

## Referencias de integración
https://alertingauthority.wmo.int/authorities.php?recId=44
https://endpoints.bsky.app/
https://github.com/xdevplatform/docs/blob/main/x-api/posts/search/quickstart/recent-search.mdx
https://render.com/docs/docker
https://render.com/docs/health-checks
https://render.com/docs/configure-environment-variables
