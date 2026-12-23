# umc-qr-internships

Sistema de verificación de pasantías universitarias mediante códigos QR firmados con HMAC-SHA256 (Django 5, Django REST Framework, PostgreSQL, Docker y Nginx).

## Propósito

Permite a coordinadores académicos emitir expedientes verificables de estudiantes candidatos a pasantías (perfil académico, estatus de solvencia médica, cursos certificados y experiencia) y a empresas receptoras validar su autenticidad en tiempo real mediante lectura de código QR con protección criptográfica contra alteración.

## Estructura Inicial

```text
umc-qr-internships/
├── config/          # Configuración Django, enrutamiento y WSGI/ASGI
├── internships/     # Modelos de dominio, migraciones y panel admin
├── manage.py
├── pyproject.toml
├── requirements.txt
└── requirements-dev.txt
```

## Licencia

MIT License — Leonardo Conde (2026).
