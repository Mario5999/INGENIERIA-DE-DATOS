from uuid import uuid4

import anyio
from fastapi import APIRouter, Depends, HTTPException, Request, status
from psycopg import errors

from app.core.security import create_access_token, hash_password
from app.dependencies.auth import check_password, get_current_user
from app.schemas.auth import LoginRequest, StudentRegistration, StudentRegistrationResponse, TokenResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me")
async def current_user(user=Depends(get_current_user)):
    return user


@router.post(
    "/registro",
    response_model=StudentRegistrationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register_student(payload: StudentRegistration, request: Request):
    user_id = uuid4()
    email = str(payload.correo).strip().lower()
    hashed_password = await anyio.to_thread.run_sync(hash_password, payload.password)
    try:
        async with request.app.state.postgres.connection() as connection:
            async with connection.transaction():
                role_cursor = await connection.execute(
                    "SELECT rol_id FROM miraiacademy.rol WHERE nombre = 'Estudiante'"
                )
                role = await role_cursor.fetchone()
                if role is None:
                    raise HTTPException(status_code=500, detail="El rol estudiante no está configurado.")
                await connection.execute(
                    """
                    INSERT INTO miraiacademy.usuario (usuario_id, rol_id, correo, password_hash)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (user_id, role["rol_id"], email, hashed_password),
                )
                await connection.execute(
                    """
                    INSERT INTO miraiacademy.estudiante (usuario_id, nombre, apellido)
                    VALUES (%s, %s, %s)
                    """,
                    (user_id, payload.nombre, payload.apellido),
                )
    except errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="Ya existe una cuenta con ese correo.") from None

    return StudentRegistrationResponse(usuario_id=str(user_id), correo=email)


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, request: Request):
    email = str(payload.correo).strip().lower()
    async with request.app.state.postgres.connection() as connection:
        cursor = await connection.execute(
            """
            SELECT u.usuario_id, u.password_hash, u.estado, r.nombre AS rol
            FROM miraiacademy.usuario AS u
            JOIN miraiacademy.rol AS r ON r.rol_id = u.rol_id
            WHERE LOWER(u.correo) = %s
            """,
            (email,),
        )
        user = await cursor.fetchone()

    invalid = HTTPException(
        status_code=401,
        detail="Correo o contraseña incorrectos, o cuenta inactiva.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if user is None or user["estado"] != "activo":
        raise invalid
    if not await check_password(payload.password, user["password_hash"]):
        raise invalid

    token = create_access_token(user["usuario_id"], request.app.state.settings)
    return TokenResponse(access_token=token, rol=user["rol"].lower())
