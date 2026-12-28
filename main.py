import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import Column, MetaData, String, Table, insert, select
from sqlalchemy.exc import IntegrityError

from database import engine

secret = os.environ["JWT_SECRET"]
ttl = int(os.getenv("TOKEN_MINUTES", "30"))
if len(secret.encode()) < 32 or ttl <= 0:
    raise RuntimeError("Revisa JWT_SECRET y TOKEN_MINUTES")

app = FastAPI(title="Autenticación JWT")
metadata = MetaData()
users = Table(
    "users", metadata,
    Column("username", String(40), primary_key=True),
    Column("password_hash", String(60), nullable=False),
    Column("role", String(10), nullable=False, default="user"),
)
metadata.create_all(engine)
bearer = HTTPBearer()


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(pattern=r"^[a-zA-Z0-9_]{3,40}$")
    password: SecretStr


def password_bytes(data: Credentials):
    raw = data.password.get_secret_value().encode()
    if not 10 <= len(raw) <= 72:
        raise HTTPException(422, "La contraseña debe ocupar entre 10 y 72 bytes")
    return raw


@app.post("/register", status_code=201)
def register(data: Credentials):
    digest = bcrypt.hashpw(password_bytes(data), bcrypt.gensalt()).decode()
    try:
        with engine.begin() as db:
            db.execute(insert(users).values(username=data.username, password_hash=digest))
    except IntegrityError:
        raise HTTPException(409, "Usuario ya registrado")
    return {"username": data.username, "role": "user"}


@app.post("/login")
def login(data: Credentials):
    raw = password_bytes(data)
    with engine.connect() as db:
        digest = db.scalar(select(users.c.password_hash).where(users.c.username == data.username))
    if not digest or not bcrypt.checkpw(raw, digest.encode()):
        raise HTTPException(401, "Credenciales incorrectas")
    expires = datetime.now(timezone.utc) + timedelta(minutes=ttl)
    token = jwt.encode({"sub": data.username, "exp": expires}, secret, algorithm="HS256")
    return {"access_token": token, "token_type": "bearer"}


def current_user(auth: HTTPAuthorizationCredentials = Depends(bearer)):
    try:
        claims = jwt.decode(auth.credentials, secret, algorithms=["HS256"],
                            options={"require": ["sub", "exp"]})
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Token inválido o vencido")
    # Consultar el rol en cada petición permite revocar permisos sin esperar al vencimiento.
    with engine.connect() as db:
        role = db.scalar(select(users.c.role).where(users.c.username == claims["sub"]))
    if not role:
        raise HTTPException(401, "Usuario desconocido")
    return {"username": claims["sub"], "role": role}


@app.get("/me")
def profile(user: dict = Depends(current_user)):
    return user


@app.get("/admin/users")
def list_users(user: dict = Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Se requiere rol admin")
    with engine.connect() as db:
        return list(db.scalars(select(users.c.username).order_by(users.c.username)))
