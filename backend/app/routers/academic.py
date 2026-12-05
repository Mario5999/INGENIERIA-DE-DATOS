import re
import unicodedata
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status
from psycopg import errors

from app.dependencies.auth import get_current_user, require_admin, require_estudiante, require_profesor
from app.schemas.academic import CourseCreate, CourseResponse, EnrollmentResponse, ThemeCreate, ThemeResponse
from app.services.outbox import add_event, event_status, process_available

router = APIRouter(tags=["academia"])


def _slug(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_value = normalized.encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", ascii_value).strip("-")


@router.post("/temas", response_model=ThemeResponse, status_code=status.HTTP_201_CREATED)
async def create_theme(
    payload: ThemeCreate,
    request: Request,
    admin: Annotated[dict, Depends(require_admin)],
):
    theme_id = uuid4()
    slug = _slug(payload.slug or payload.nombre)
    if not slug:
        raise HTTPException(status_code=422, detail="El nombre/slug debe incluir caracteres alfanuméricos.")
    try:
        async with request.app.state.postgres.connection() as connection:
            cursor = await connection.execute(
                """
                INSERT INTO miraiacademy.tema (tema_id, nombre, slug, descripcion)
                VALUES (%s, %s, %s, %s)
                RETURNING tema_id, nombre, slug, descripcion
                """,
                (theme_id, payload.nombre, slug, payload.descripcion),
            )
            theme = await cursor.fetchone()
    except errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="Ya existe un tema con ese slug.") from None
    return theme


@router.get("/temas", response_model=list[ThemeResponse])
async def list_themes(request: Request, admin: Annotated[dict, Depends(require_admin)]):
    async with request.app.state.postgres.connection() as connection:
        cursor = await connection.execute(
            "SELECT tema_id, nombre, slug, descripcion FROM miraiacademy.tema ORDER BY nombre"
        )
        return await cursor.fetchall()


@router.get("/catalogo/temas", response_model=list[ThemeResponse])
async def list_public_topics(request: Request):
    async with request.app.state.postgres.connection() as connection:
        cursor = await connection.execute(
            "SELECT tema_id, nombre, slug, descripcion FROM miraiacademy.tema ORDER BY nombre"
        )
        return await cursor.fetchall()


@router.post("/cursos", response_model=CourseResponse, status_code=status.HTTP_201_CREATED)
async def create_course(
    payload: CourseCreate,
    request: Request,
    professor: Annotated[dict, Depends(require_profesor)],
):
    if len(set(payload.tema_ids)) != len(payload.tema_ids):
        raise HTTPException(status_code=422, detail="No repitas temas en el curso.")
    course_id = uuid4()
    event_id = uuid4()
    slug = _slug(payload.nombre)
    if not slug:
        raise HTTPException(status_code=422, detail="El nombre debe incluir caracteres alfanuméricos.")

    try:
        async with request.app.state.postgres.connection() as connection:
            async with connection.transaction():
                cursor = await connection.execute(
                    """
                    SELECT tema_id, nombre, slug FROM miraiacademy.tema
                    WHERE tema_id = ANY(%s)
                    ORDER BY tema_id
                    """,
                    (payload.tema_ids,),
                )
                themes = await cursor.fetchall()
                if len(themes) != len(payload.tema_ids):
                    raise HTTPException(status_code=422, detail="Uno o más temas no existen.")
                cursor = await connection.execute(
                    """
                    INSERT INTO miraiacademy.curso (curso_id, nombre, slug, descripcion, creado_por)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING curso_id, nombre, slug, descripcion, estado
                    """,
                    (course_id, payload.nombre, slug, payload.descripcion, professor["usuario_id"]),
                )
                course = await cursor.fetchone()
                await connection.execute(
                    "INSERT INTO miraiacademy.profesor_curso (profesor_id, curso_id) VALUES (%s, %s)",
                    (professor["usuario_id"], course_id),
                )
                for theme_id in payload.tema_ids:
                    await connection.execute(
                        "INSERT INTO miraiacademy.curso_tema (curso_id, tema_id) VALUES (%s, %s)",
                        (course_id, theme_id),
                    )
                graph_payload = {
                    "curso_id": str(course_id),
                    "nombre": course["nombre"],
                    "slug": course["slug"],
                    "temas": [
                        {"tema_id": str(theme["tema_id"]), "nombre": theme["nombre"], "slug": theme["slug"]}
                        for theme in themes
                    ],
                }
                await add_event(
                    connection, event_id, "curso.temas.proyectar", "curso", course_id, graph_payload
                )
    except errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="Ya existe un curso con ese slug.") from None

    await process_available(
        request.app.state.postgres, request.app.state.neo4j, event_id=event_id
    )
    course["temas"] = themes
    course["sincronizacion_grafo"] = await event_status(request.app.state.postgres, event_id)
    return course


@router.get("/cursos", response_model=list[CourseResponse])
async def list_published_courses(request: Request):
    async with request.app.state.postgres.connection() as connection:
        cursor = await connection.execute(
            """
            SELECT c.curso_id, c.nombre, c.slug, c.descripcion, c.estado,
                   COALESCE(
                       json_agg(json_build_object(
                           'tema_id', t.tema_id, 'nombre', t.nombre,
                           'slug', t.slug, 'descripcion', t.descripcion
                       )) FILTER (WHERE t.tema_id IS NOT NULL), '[]'::json
                   ) AS temas
            FROM miraiacademy.curso AS c
            LEFT JOIN miraiacademy.curso_tema AS ct ON ct.curso_id = c.curso_id
            LEFT JOIN miraiacademy.tema AS t ON t.tema_id = ct.tema_id
            WHERE c.estado = 'publicado'
            GROUP BY c.curso_id
            ORDER BY c.nombre
            """
        )
        return await cursor.fetchall()


@router.post("/cursos/{course_id}/publicar")
async def publish_course(course_id: UUID, request: Request, professor: Annotated[dict, Depends(require_profesor)]):
    async with request.app.state.postgres.connection() as connection:
        async with connection.transaction():
            cursor = await connection.execute(
                """
                SELECT c.estado,
                       EXISTS (SELECT 1 FROM miraiacademy.profesor_curso pc
                               WHERE pc.curso_id = c.curso_id AND pc.profesor_id = %s) AS asignado,
                       EXISTS (SELECT 1 FROM miraiacademy.curso_tema ct
                               WHERE ct.curso_id = c.curso_id) AS tiene_temas
                FROM miraiacademy.curso c WHERE c.curso_id = %s FOR UPDATE
                """,
                (professor["usuario_id"], course_id),
            )
            course = await cursor.fetchone()
            if course is None:
                raise HTTPException(status_code=404, detail="Curso no encontrado.")
            if not course["asignado"]:
                raise HTTPException(status_code=403, detail="No estás asignado a este curso.")
            if not course["tiene_temas"]:
                raise HTTPException(status_code=409, detail="Asocia al menos un tema antes de publicar.")
            if course["estado"] == "archivado":
                raise HTTPException(status_code=409, detail="No se puede publicar un curso archivado.")
            await connection.execute(
                "UPDATE miraiacademy.curso SET estado = 'publicado', actualizado_en = CURRENT_TIMESTAMP WHERE curso_id = %s",
                (course_id,),
            )
    return {"curso_id": str(course_id), "estado": "publicado"}


@router.post("/cursos/{course_id}/inscribir", response_model=EnrollmentResponse)
async def enroll_student(
    course_id: UUID,
    request: Request,
    student: Annotated[dict, Depends(require_estudiante)],
):
    event_id = uuid4()
    async with request.app.state.postgres.connection() as connection:
        async with connection.transaction():
            cursor = await connection.execute(
                "SELECT estado FROM miraiacademy.curso WHERE curso_id = %s FOR SHARE", (course_id,)
            )
            course = await cursor.fetchone()
            if course is None:
                raise HTTPException(status_code=404, detail="Curso no encontrado.")
            if course["estado"] != "publicado":
                raise HTTPException(status_code=409, detail="Solo puedes inscribirte en cursos publicados.")

            cursor = await connection.execute(
                """
                INSERT INTO miraiacademy.inscripcion AS i (estudiante_id, curso_id)
                VALUES (%s, %s)
                ON CONFLICT (estudiante_id, curso_id) DO UPDATE
                SET estado = 'activa', actualizado_en = CURRENT_TIMESTAMP
                WHERE i.estado = 'baja'
                RETURNING inscripcion_id
                """,
                (student["usuario_id"], course_id),
            )
            enrollment = await cursor.fetchone()
            if enrollment is None:
                cursor = await connection.execute(
                    "SELECT estado FROM miraiacademy.inscripcion WHERE estudiante_id = %s AND curso_id = %s",
                    (student["usuario_id"], course_id),
                )
                existing = await cursor.fetchone()
                detail = (
                    "Ya completaste este curso."
                    if existing["estado"] == "completada"
                    else "Ya tienes una inscripción activa en este curso."
                )
                raise HTTPException(status_code=409, detail=detail)
            enrollment_id = enrollment["inscripcion_id"]
            await add_event(
                connection,
                event_id,
                "inscripcion.proyectar",
                "estudiante",
                student["usuario_id"],
                {"estudiante_id": str(student["usuario_id"]), "curso_id": str(course_id)},
            )

    await process_available(request.app.state.postgres, request.app.state.neo4j, event_id=event_id)
    return EnrollmentResponse(
        inscripcion_id=enrollment_id,
        curso_id=course_id,
        estudiante_id=student["usuario_id"],
        estado="activa",
        sincronizacion_grafo=await event_status(request.app.state.postgres, event_id),
    )


@router.get("/cursos/{course_id}/estudiantes")
async def list_course_students(course_id: UUID, request: Request, user: Annotated[dict, Depends(get_current_user)]):
    from app.services.authorization import ensure_course_access

    await ensure_course_access(request, user, course_id)
    async with request.app.state.postgres.connection() as connection:
        cursor = await connection.execute(
            """
            SELECT e.usuario_id, e.nombre, e.apellido
            FROM miraiacademy.inscripcion i
            JOIN miraiacademy.estudiante e ON e.usuario_id = i.estudiante_id
            JOIN miraiacademy.usuario u ON u.usuario_id = e.usuario_id
            WHERE i.curso_id = %s AND i.estado = 'activa' AND u.estado = 'activo'
            ORDER BY e.apellido, e.nombre
            """,
            (course_id,),
        )
        return await cursor.fetchall()


@router.get("/profesores/me/cursos")
async def list_professor_courses(request: Request, professor: Annotated[dict, Depends(require_profesor)]):
    async with request.app.state.postgres.connection() as connection:
        cursor = await connection.execute(
            """
            SELECT c.curso_id, c.nombre, c.descripcion, c.estado,
                   COALESCE(json_agg(json_build_object('tema_id', t.tema_id, 'nombre', t.nombre))
                     FILTER (WHERE t.tema_id IS NOT NULL), '[]'::json) AS temas
            FROM miraiacademy.profesor_curso pc
            JOIN miraiacademy.curso c ON c.curso_id = pc.curso_id
            LEFT JOIN miraiacademy.curso_tema ct ON ct.curso_id = c.curso_id
            LEFT JOIN miraiacademy.tema t ON t.tema_id = ct.tema_id
            WHERE pc.profesor_id = %s AND c.estado <> 'archivado'
            GROUP BY c.curso_id ORDER BY c.creado_en DESC
            """,
            (professor["usuario_id"],),
        )
        return await cursor.fetchall()


@router.get("/estudiantes/me/cursos")
async def list_student_courses(request: Request, student: Annotated[dict, Depends(require_estudiante)]):
    async with request.app.state.postgres.connection() as connection:
        cursor = await connection.execute(
            """
            SELECT c.curso_id, c.nombre, c.descripcion, c.estado, i.estado AS estado_inscripcion,
                   COALESCE(json_agg(json_build_object('tema_id', t.tema_id, 'nombre', t.nombre))
                     FILTER (WHERE t.tema_id IS NOT NULL), '[]'::json) AS temas
            FROM miraiacademy.inscripcion i
            JOIN miraiacademy.curso c ON c.curso_id = i.curso_id
            LEFT JOIN miraiacademy.curso_tema ct ON ct.curso_id = c.curso_id
            LEFT JOIN miraiacademy.tema t ON t.tema_id = ct.tema_id
            WHERE i.estudiante_id = %s AND i.estado IN ('activa', 'completada')
            GROUP BY c.curso_id, i.estado ORDER BY c.nombre
            """,
            (student["usuario_id"],),
        )
        return await cursor.fetchall()


@router.get("/admin/usuarios")
async def list_users(request: Request, admin: Annotated[dict, Depends(require_admin)]):
    async with request.app.state.postgres.connection() as connection:
        cursor = await connection.execute(
            """
            SELECT u.usuario_id, u.correo, u.estado, r.nombre AS rol,
                   COALESCE(e.nombre, p.nombre) AS nombre,
                   COALESCE(e.apellido, p.apellido) AS apellido
            FROM miraiacademy.usuario u JOIN miraiacademy.rol r USING (rol_id)
            LEFT JOIN miraiacademy.estudiante e USING (usuario_id)
            LEFT JOIN miraiacademy.profesor p USING (usuario_id)
            ORDER BY r.nombre, apellido, nombre, u.correo
            """
        )
        return await cursor.fetchall()


@router.patch("/admin/usuarios/{user_id}/estado")
async def set_user_state(user_id: UUID, payload: dict, request: Request, admin: Annotated[dict, Depends(require_admin)]):
    state = payload.get("estado")
    if state not in {"activo", "inactivo"}:
        raise HTTPException(status_code=422, detail="El estado debe ser activo o inactivo.")
    async with request.app.state.postgres.connection() as connection:
        cursor = await connection.execute(
            "UPDATE miraiacademy.usuario SET estado=%s, actualizado_en=CURRENT_TIMESTAMP WHERE usuario_id=%s RETURNING usuario_id, estado",
            (state, user_id),
        )
        row = await cursor.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado.")
    return row
