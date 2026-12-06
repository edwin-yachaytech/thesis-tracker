# Seguimiento de titulación

Aplicación web para acompañar un trabajo de titulación desde **Titulación 1** hasta **Titulación 2**. La
universidad no interviene: el estudiante crea su proyecto, **invita a su tutor por correo** y el tutor decide si
acepta. El mismo tutor sigue las dos etapas, revisa cada entrega y aprueba los hitos.

| Pieza | Tecnología |
| --- | --- |
| API REST | FastAPI, SQLAlchemy 2, Pydantic, JWT con refresh token rotativo, bcrypt |
| Base de datos | MySQL 8 (producción) o SQLite (desarrollo y demostración, sin instalar nada) |
| Interfaz web | React 18 + Vite, compilada en `app/static` y servida por la propia API |
| Migraciones | Alembic |
| Correo | Consola en desarrollo; API HTTPS de Brevo en producción |
| Pruebas | 83 pruebas con pytest (SQLite y MySQL) y una prueba de extremo a extremo con navegador |

## Inicio rápido en Windows (PowerShell)

No necesitas Node, MySQL ni Docker. Solo Python 3.12 (comprueba con `py --version`).

```powershell
cd ruta\a\thesis-tracker
py -m venv venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m app.seed_demo
python -m uvicorn app.main:app --reload
```

Abre **http://127.0.0.1:8000**. La documentación interactiva de la API está en **/api/docs**.

Cada ventana nueva de PowerShell necesita `Set-ExecutionPolicy` y `Activate.ps1` otra vez, y hay que estar dentro de
la carpeta del proyecto.

### Cuentas de demostración

La contraseña de todas es `Demo1234!` (solo existen si ejecutaste `python -m app.seed_demo`).

| Cuenta | Qué muestra |
| --- | --- |
| `luis@example.com` | Tutor de Ana y de Beto: panel con cola de revisiones |
| `ana@example.com` | Titulación 1: un hito aprobado y otro en revisión |
| `beto@example.com` | Titulación 2: un hito atrasado esperando revisión |
| `carla@example.com` | Proyecto nuevo con una invitación pendiente a Luis |

El script imprime el enlace de la invitación de Carla: ábrelo con la sesión de Luis para aceptarla.
`python -m app.seed_demo --reset` borra todo y vuelve a crear los datos.

## Recorrido sugerido para la demostración

1. Entra como **Carla**: ve su invitación pendiente y el enlace de respaldo para copiarlo.
2. Entra como **Luis** y abre ese enlace: acepta y mira cómo se crean los hitos de Titulación 1 y 2.
3. Entra como **Ana**: su línea de tiempo muestra el primer hito aprobado y, en su historial, que el tutor pidió
   cambios en la versión 1 y aprobó la versión 2.
4. Vuelve a **Luis**: en *Mis estudiantes* aparece la cola de revisiones. Aprueba la *Metodología* de Ana.
5. Con Luis, en el proyecto de Ana, ya se habilita **Pasar a Titulación 2**: úsalo y mira cómo Ana desbloquea sus hitos.
6. Entra como **Beto**: su hito de Titulación 2 está atrasado; el panel del tutor lo destaca en rojo.

## Pruebas

```powershell
pip install -r requirements-dev.txt
python -m pytest -q                 # 83 pruebas sobre SQLite (en memoria)
ruff check .                        # análisis estático
```

Sobre MySQL 8 (la base debe existir y estar vacía; las pruebas la limpian):

```powershell
$env:TEST_DATABASE_URL = "mysql+pymysql://root:contraseña@127.0.0.1:3306/tt_test?charset=utf8mb4"
python -m pytest -q
```

Prueba de extremo a extremo con navegador (estudiante y tutor en sesiones separadas; guarda capturas en
`docs/capturas`):

```powershell
pip install -r requirements-e2e.txt
python -m playwright install chromium
python scripts/e2e.py
```

Tiempos de respuesta de las lecturas (meta: percentil 95 menor a 300 ms):

```powershell
python scripts/measure_latency.py
```

## MySQL y migraciones

El esquema vive en tres formas equivalentes: `app/models.py`, la migración `migrations/versions/0001_esquema_inicial.py`
y el SQL de referencia `docs/thesis_tracker_schema.sql`. `scripts/compare_schemas.py` las compara entre sí.

```powershell
# En MySQL, crea la base y aplica la migración
mysql -u root -p -e "CREATE DATABASE thesis_tracker CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"
$env:DATABASE_URL = "mysql+pymysql://root:contraseña@127.0.0.1:3306/thesis_tracker?charset=utf8mb4"
$env:AUTO_CREATE_SCHEMA = "false"
alembic upgrade head
python -m uvicorn app.main:app
```

Con SQLite, `AUTO_CREATE_SCHEMA=true` (por defecto) crea las tablas al arrancar. No mezcles las dos formas en una
misma base: si las tablas ya las creó la aplicación, `alembic upgrade head` fallará porque ya existen.

## Despliegue en Render

Misma idea del Workshop 6: GitHub Actions valida cada cambio y Render despliega solo cuando pasan los checks.

1. Sube el proyecto a GitHub. **Incluye `app/static`** (es la interfaz ya compilada); no subas `.env` ni archivos `.db`.
2. En Render: **New → Web Service**, conecta el repositorio, rama `main`.
3. **Build Command:** `pip install -r requirements.txt`
4. **Start Command:** `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
5. En **Settings → Auto-Deploy** elige *After CI Checks Pass*.
6. Variables de entorno:

| Variable | Valor |
| --- | --- |
| `APP_ENV` | `production` |
| `AUTO_CREATE_SCHEMA` | `false` |
| `DATABASE_URL` | La URL de tu MySQL (si empieza con `mysql://`, la aplicación la convierte sola) |
| `JWT_SECRET` | Un valor largo y aleatorio (`python -c "import secrets; print(secrets.token_urlsafe(48))"`) |
| `PUBLIC_URL` | La URL pública, por ejemplo `https://mi-app.onrender.com` |
| `EMAIL_BACKEND` | `brevo` |
| `BREVO_API_KEY`, `EMAIL_FROM` | La clave de la API y un remitente ya verificado en Brevo |
| `ALLOWED_EMAIL_DOMAIN` | `yachaytech.edu.ec` (por defecto). Solo se aceptan correos de ese dominio al registrarse e invitar; no se verifica el buzón |

**Dónde alojar MySQL.** Render no ofrece MySQL administrado (se corre como servicio privado de pago), y el plan
gratuito de MySQL de Aiven ya no admite servicios nuevos. Revisa las opciones con tu tutor antes de contar con una.

**TiDB Cloud Starter (probado).** Es gratuito, no pide tarjeta y es compatible con MySQL, aunque no es MySQL. Las 82
pruebas pasaron contra una instancia Starter (TiDB v8.5.3), con dos condiciones:

1. En la instancia nueva, antes de crear las tablas, activa las restricciones CHECK (vienen apagadas):
   `SET GLOBAL tidb_enable_check_constraint = ON;` y comprueba con `SELECT @@tidb_enable_check_constraint;` (debe dar 1).
   Con la variable apagada TiDB acepta datos que el esquema debería rechazar.
2. Las llaves foráneas hacia `users` no declaran `ON DELETE RESTRICT`: TiDB rechaza esa cláusula sobre columnas que
   también usa un CHECK. El valor por defecto (NO ACTION) impide igual borrar usuarios con datos.

La conexión exige TLS. Descarga el certificado desde el botón *Connect* de la instancia, guárdalo en `certs/` y usa:

```
DATABASE_URL=mysql+pymysql://USUARIO:CLAVE@HOST:4000/BASE?ssl_ca=certs/isrgrootx1.pem&ssl_verify_cert=true&ssl_verify_identity=true
```

La clave debe ir codificada para URL (por ejemplo, `@` como `%40`). Las pruebas contra una base remota son lentas (unos
15 minutos desde Ecuador hacia EE. UU.) y **borran las tablas de la base que uses**: apunta `TEST_DATABASE_URL` solo a una
base de pruebas. Plan gratuito: 5 GiB de almacenamiento y 50 millones de unidades de solicitud al mes por instancia.
Al llegar al límite rechaza conexiones nuevas, sin cobrar. No se probó el despliegue en Render con TiDB.

**Correo.** Los servicios web gratuitos de Render bloquean los puertos SMTP 25, 465 y 587, por eso la aplicación envía
por la API HTTPS de Brevo. Si el correo falla, la invitación no se pierde: el estudiante ve un enlace que puede
copiar y enviar por otro medio.

## Estructura

```
app/               API: main.py, models.py, services.py (reglas), routers/, security.py, emailer.py, seed_demo.py
app/static/        Interfaz compilada (la genera frontend/)
frontend/          Código fuente de la interfaz (React + Vite)
migrations/        Alembic
tests/             83 pruebas con pytest
scripts/           e2e.py, measure_latency.py, compare_schemas.py
docs/              Esquema SQL, plan de evaluación de usabilidad y capturas
```

Para modificar la interfaz hace falta Node 20 o superior:

```powershell
cd frontend
npm ci
npm run dev        # http://127.0.0.1:5173, con la API en el puerto 8000
npm run build      # recompila en ../app/static
```

## Decisiones de diseño y límites

- **Sin rol global.** Ser estudiante o tutor depende del proyecto, y cada petición se autoriza por esa relación. Quien
  no tiene permiso recibe 403.
- **Las entregas son enlaces**, no archivos. Evita almacenamiento y riesgos de subida; subir archivos queda como mejora.
- **Un proyecto abierto por estudiante** y una sola invitación pendiente por proyecto, impuestos por la base de datos.
- **Las contraseñas usan bcrypt; de los tokens de refresco y de invitación solo se guarda el hash.**
- **Cualquiera puede registrarse como tutor**, porque no hay verificación institucional. Un tutor solo ve los proyectos
  cuya invitación aceptó, y el estudiante elige a quién invita.
- **El correo no se verifica al registrarse.** Aceptar una invitación exige que el correo de la cuenta coincida con el
  invitado, pero no se comprueba que el usuario controle ese buzón. Es el principal punto a endurecer.
- **El refresh token se guarda en `localStorage`**, lo que lo expone a un ataque XSS. Es una simplificación para un
  proyecto académico.
- **Límite de intentos de inicio de sesión en memoria**: vale para un solo proceso.
- **No incluye** login con GitHub, notificaciones por correo de los avisos de revisión, ni subida de archivos.
- Probado en Linux con Python 3.12, MySQL 8.0.46 y SQLite 3.45. No se probó en Windows, ni el envío real por Brevo.

## Versiones con las que se probó

Python 3.12, FastAPI 0.165, SQLAlchemy 2.1, Pydantic 2.14, Alembic 1.20, PyJWT 2.7 y 2.15, bcrypt 5.0, Uvicorn 0.55,
React 18.3, Vite 5.4.
