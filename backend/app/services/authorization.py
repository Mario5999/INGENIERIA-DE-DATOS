from uuid import UUID

from fastapi import HTTPException, Request


async def ensure_professor_assigned(request: Request, professor_id: UUID, course_id: UUID) -> None:
    async with request.app.state.postgres.connection() as connection:
        cursor = await connection.execute(
            "SELECT 1 FROM miraiacademy.profesor_curso WHERE profesor_id = %s AND curso_id = %s",
            (professor_id, course_id),
        )
        if await cursor.fetchone() is None:
            raise HTTPException(status_code=403, detail="No estás asignado a este curso.")


async def ensure_course_access(request: Request, user: dict, course_id: UUID) -> None:
    if user["rol"] == "administrador":
        return
    async with request.app.state.postgres.connection() as connection:
        if user["rol"] == "profesor":
            cursor = await connection.execute(
                "SELECT 1 FROM miraiacademy.profesor_curso WHERE profesor_id = %s AND curso_id = %s",
                (user["usuario_id"], course_id),
            )
        else:
            cursor = await connection.execute(
                """
                SELECT 1 FROM miraiacademy.inscripcion
                WHERE estudiante_id = %s AND curso_id = %s AND estado = 'activa'
                """,
                (user["usuario_id"], course_id),
            )
        if await cursor.fetchone() is None:
            raise HTTPException(status_code=403, detail="No tienes acceso a este curso.")
