from typing import Annotated
from uuid import UUID

import anyio
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from app.core.security import verify_password

bearer_scheme = HTTPBearer(auto_error=False)
password_hash = PasswordHash.recommended()


async def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> dict:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Credenciales inválidas o sesión expirada.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized

    settings = request.app.state.settings
    try:
        claims = jwt.decode(
            credentials.credentials,
            settings.jwt_secret_key.get_secret_value(),
            algorithms=["HS256"],
            options={"require": ["sub", "exp", "iat", "type"]},
        )
        if claims.get("type") != "access":
            raise unauthorized
        user_id = UUID(claims["sub"])
    except (jwt.InvalidTokenError, ValueError, KeyError, TypeError):
        raise unauthorized from None

    async with request.app.state.postgres.connection() as connection:
        cursor = await connection.execute(
            """
            SELECT u.usuario_id, r.nombre AS rol
            FROM miraiacademy.usuario AS u
            JOIN miraiacademy.rol AS r ON r.rol_id = u.rol_id
            WHERE u.usuario_id = %s AND u.estado = 'activo'
            """,
            (user_id,),
        )
        user = await cursor.fetchone()
    if user is None:
        raise unauthorized
    return {"usuario_id": user["usuario_id"], "rol": user["rol"].lower()}


def require_role(role: str):
    async def dependency(user: Annotated[dict, Depends(get_current_user)]) -> dict:
        if user["rol"] != role:
            raise HTTPException(status_code=403, detail="No tienes permiso para esta operación.")
        return user

    return dependency


require_estudiante = require_role("estudiante")
require_profesor = require_role("profesor")
require_admin = require_role("administrador")


async def check_password(password: str, hashed: str) -> bool:
    return await anyio.to_thread.run_sync(verify_password, password, hashed)
