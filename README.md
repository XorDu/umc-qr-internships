# umc-qr-internships

[![CI](https://github.com/XorDu/umc-qr-internships/actions/workflows/ci.yml/badge.svg)](https://github.com/XorDu/umc-qr-internships/actions/workflows/ci.yml)

Sistema de verificación de pasantías universitarias mediante códigos QR firmados con HMAC-SHA256 (Django 5, Django REST Framework, PostgreSQL, Docker y Nginx).

## Arquitectura y Flujo de Verificación

```text
Coordinador (Auth Token/Session)
  └─> POST /api/v1/students/<id>/qr-tokens/
        └─> Genera token_id (UUID) + HMAC-SHA256(token_id:student_id)
              └─> Renderiza QR SVG (/api/v1/qr-tokens/<token_id>/qr.svg?sig=...)

Empresa Receptora (Escaneo móvil / API)
  └─> GET /verify/<token_id>/?sig=...  (HTML)
  └─> GET /api/v1/verify/<token_id>/?sig=...&company=...  (JSON)
        └─> Verificación en tiempo constante (hmac.compare_digest)
        └─> Validación de expiración y revocación + select_for_update()
        └─> Registro en VerificationAuditLog (VALID / EXPIRED / REVOKED / INVALID_SIGNATURE / NOT_FOUND)
```

## Modelo de Datos

- **`StudentProfile`**: `student_code` (único/indexado), `full_name`, `career`, `semester`, `gpa`, `availability_status`, `medical_clearance_status`, `medical_clearance_date`, `medical_notes_public`.
- **`CourseCertification`**: cursos y credenciales vinculados al estudiante.
- **`ExperienceRecord`**: experiencia previa o proyectos académicos.
- **`QRVerificationToken`**: `token_id` (UUID único), firma hexadecimal HMAC-SHA256, fecha de expiración, estado de revocación y contador atómico de verificaciones.
- **`VerificationAuditLog`**: trazabilidad inmutable de cada intento de verificación (IP, User-Agent, empresa, resultado).

## Endpoints Principales

| Método | Ruta | Acceso | Descripción |
| :--- | :--- | :--- | :--- |
| `GET` | `/health/` | Público | Verifica conexión activa a base de datos |
| `GET` | `/verify/<token_id>/?sig=...` | Público | Dossier HTML minimalista para escaneo QR móvil |
| `GET` | `/api/v1/verify/<token_id>/?sig=...` | Público | Verificación JSON del expediente |
| `GET` | `/api/v1/qr-tokens/<token_id>/qr.svg?sig=...` | Público | Código QR en formato `image/svg+xml` |
| `GET/POST` | `/api/v1/students/` | Staff | Listado y creación de perfiles estudiantiles |
| `GET/PATCH/DELETE` | `/api/v1/students/<id>/` | Staff | Gestión individual de estudiante |
| `GET/POST` | `/api/v1/courses/` | Staff | Registro de certificaciones y cursos |
| `GET/POST` | `/api/v1/experiences/` | Staff | Registro de experiencia laboral/académica |
| `POST` | `/api/v1/students/<id>/qr-tokens/` | Staff | Emisión de token QR firmado HMAC-SHA256 |
| `POST` | `/api/v1/qr-tokens/<token_id>/revoke/` | Staff | Revocación inmediata de token QR |
| `GET` | `/api/v1/audit-logs/` | Staff | Consulta de bitácora de verificaciones |

## Ejecución Local y Pruebas

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt

python manage.py migrate
python manage.py seed_demo_data
python -m pytest -v
python manage.py runserver
```

Cuando `DATABASE_URL` no está definida, Django utiliza SQLite local automáticamente. Para PostgreSQL:

```bash
export DATABASE_URL="postgresql://umc:password@localhost:5432/umc_internships"
```

## Despliegue con Docker, PostgreSQL y Nginx

```bash
cp .env.example .env
# Editar credenciales en .env
docker compose up -d --build
```

## Ejemplos `curl`

```bash
curl -s http://127.0.0.1:8000/health/

# Emitir token QR (requiere token de usuario staff)
curl -s -X POST http://127.0.0.1:8000/api/v1/students/1/qr-tokens/ \
  -H "Authorization: Token <STAFF_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"valid_days": 30}'

# Verificar expediente como empresa
curl -s "http://127.0.0.1:8000/api/v1/verify/<TOKEN_ID>/?sig=<HMAC_SIG>&company=Naviera%20SA"
```

## Licencia

MIT License — Leonardo Conde (2026).
