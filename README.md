# API de autenticación con JWT

Ejercicio de backend con FastAPI, PostgreSQL y bcrypt. El registro crea cuentas de tipo `user`. El servidor firma un token temporal al validar la contraseña y consulta el rol actual en cada petición protegida.

## Levantar el entorno local

Con Docker Compose y OpenSSL, ejecuta desde la raíz del repositorio en Bash.

```bash
export DB_PASSWORD=$(openssl rand -hex 24)
export JWT_SECRET=$(openssl rand -hex 32)
docker compose up --build
```

Conserva DB_PASSWORD para reutilizar el volumen de PostgreSQL. Cambiar JWT_SECRET invalida los tokens anteriores. La API crea la tabla users al arrancar.

## Probar el flujo en [Swagger UI](http://localhost:8000/docs)

1. Envía este JSON a `POST /register` y luego a `POST /login`. Usa datos ficticios.

   ```json
   {"username":"demo","password":"ejemplo-local-2026"}
   ```

2. Copia el campo `access_token` en **Authorize** y ejecuta `GET /me`. Obtendrás el usuario y su rol.
3. Comprueba que `GET /admin/users` devuelve 403. Para ensayar el rol administrador en tu entorno local, ejecuta en otra terminal con las mismas variables y repite la consulta.

   ```bash
   docker compose exec db psql -U postgres -c "UPDATE users SET role='admin' WHERE username='demo';"
   ```

El registro rechaza roles enviados por el cliente y nombres duplicados. La contraseña debe ocupar entre 10 y 72 bytes en UTF-8. Solo se guarda el hash bcrypt.

## Vercel

Importa el repositorio como FastAPI con entrada main.py. Define DATABASE_URL con la cadena PostgreSQL del proveedor y JWT_SECRET con un secreto aleatorio de 32 bytes o más. TOKEN_MINUTES es opcional y vale 30 por defecto. Usa una base dedicada y conexión con TLS. El Compose solo se usa en local.

Antes de admitir usuarios reales, añade límites de intentos, recuperación de cuentas, revocación de sesiones y migraciones versionadas.

## Pruebas

Desde un entorno virtual con Python 3.12 ejecuta los siguientes comandos.

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

Por defecto se usa una base SQLite temporal. Para comprobar PostgreSQL configura TEST_DATABASE_URL con una base exclusiva de pruebas. Las pruebas escriben registros en ella.
