import json
from datetime import datetime, timezone
from typing import Annotated
from uuid import UUID, uuid4

from bson import ObjectId
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from psycopg.types.json import Jsonb

from app.dependencies.auth import get_current_user, require_estudiante, require_profesor
from app.schemas.resources import GradeRequest, SubmissionForm, SubmissionResponse
from app.services.authorization import ensure_professor_assigned
from app.services.files import remove_saved_file, save_upload
from app.services.outbox import add_event, event_status, process_available, process_delivery_now

router = APIRouter(tags=["entregas-y-calificaciones"])


@router.get("/cursos/{course_id}/entregas")
async def list_course_submissions(course_id: UUID, request: Request, user: Annotated[dict, Depends(get_current_user)]):
    if user["rol"] == "profesor":
        await ensure_professor_assigned(request, user["usuario_id"], course_id)
    elif user["rol"] != "administrador":
        raise HTTPException(status_code=403, detail="Solo profesor asignado o administrador puede revisar entregas.")
    cursor = request.app.state.mongo_db.entregas.find({"curso_id": str(course_id)}).sort("entregado_en", -1)
    documents = await cursor.to_list(length=500)
    for document in documents:
        document["_id"] = str(document["_id"])
        if document.get("entregado_en") is not None:
            document["entregado_en"] = document["entregado_en"].isoformat()
    return documents


@router.post("/actividades/{activity_id}/entregas", response_model=SubmissionResponse, status_code=status.HTTP_201_CREATED)
async def create_submission(
    activity_id: UUID,
    request: Request,
    student: Annotated[dict, Depends(require_estudiante)],
    coautores: str = Form(...),
    contenido: str | None = Form(default=None),
    archivos: list[UploadFile] = File(default=[]),
):
    try:
        form = SubmissionForm.model_validate({"coautores": json.loads(coautores), "contenido": contenido})
    except (json.JSONDecodeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=f"Coautores inválidos: {exc}") from None
    author_ids = form.coautores
    if student["usuario_id"] not in author_ids:
        raise HTTPException(status_code=422, detail="La lista de coautores debe incluir al estudiante que registra la entrega.")
    if form.contenido is None and not archivos:
        raise HTTPException(status_code=422, detail="La entrega requiere contenido o al menos un archivo.")

    async with request.app.state.postgres.connection() as connection:
        cursor = await connection.execute(
            "SELECT curso_id, fecha_limite, estado FROM miraiacademy.actividad WHERE actividad_id = %s",
            (activity_id,),
        )
        activity = await cursor.fetchone()
        if activity is None:
            raise HTTPException(status_code=404, detail="Actividad no encontrada.")
        if activity["estado"] != "publicada":
            raise HTTPException(status_code=409, detail="La actividad no acepta entregas.")
        if activity["fecha_limite"] and activity["fecha_limite"] < datetime.now(timezone.utc):
            raise HTTPException(status_code=422, detail="La fecha límite de entrega ya pasó.")
        cursor = await connection.execute(
            "SELECT estado FROM miraiacademy.curso WHERE curso_id = %s",
            (activity["curso_id"],),
        )
        course = await cursor.fetchone()
        if course is None or course["estado"] != "publicado":
            raise HTTPException(status_code=409, detail="El curso no está publicado.")
        cursor = await connection.execute(
            """
            SELECT e.usuario_id
            FROM miraiacademy.estudiante e
            JOIN miraiacademy.usuario u ON u.usuario_id = e.usuario_id AND u.estado = 'activo'
            JOIN miraiacademy.inscripcion i ON i.estudiante_id = e.usuario_id
            WHERE i.curso_id = %s AND i.estado = 'activa' AND e.usuario_id = ANY(%s)
            """,
            (activity["curso_id"], author_ids),
        )
        eligible = {row["usuario_id"] for row in await cursor.fetchall()}
    if eligible != set(author_ids):
        raise HTTPException(status_code=422, detail="Todos los coautores deben ser estudiantes activos e inscritos en el curso.")

    delivery_id = ObjectId()
    saved_files: list[dict] = []
    try:
        for upload in archivos:
            saved_files.append(await save_upload(
                upload, activity["curso_id"], "entregas", request.app.state.settings.upload_root
            ))
        now = datetime.now(timezone.utc)
        mongo_files = [
            {key: value for key, value in file.items() if not key.startswith("_")}
            for file in saved_files
        ]
        delivery = {
            "_id": delivery_id,
            "actividad_id": str(activity_id),
            "curso_id": str(activity["curso_id"]),
            "coautores": [str(user_id) for user_id in author_ids],
            "entregado_en": now,
            "contenido": form.contenido,
            "archivos": mongo_files,
            "estado_grafo": {
                "estado": "pendiente",
                "intentos": 0,
                "actualizado_en": now,
                "ultimo_error": None,
                "version_proyectada": None,
            },
            "version": 1,
        }
        await request.app.state.mongo_db.entregas.insert_one(delivery)
    except HTTPException:
        for file in saved_files:
            remove_saved_file(file.get("_filesystem_path"))
        raise
    except Exception:
        for file in saved_files:
            remove_saved_file(file.get("_filesystem_path"))
        raise HTTPException(status_code=503, detail="No se pudo guardar la entrega en MongoDB.") from None

    graph_state = await process_delivery_now(
        request.app.state.mongo_db, request.app.state.neo4j, delivery_id
    )
    return SubmissionResponse(
        entrega_id=str(delivery_id),
        actividad_id=activity_id,
        curso_id=activity["curso_id"],
        coautores=author_ids,
        estado_grafo=graph_state,
        version=1,
    )


async def _grade_delivery(
    delivery_id: str,
    request: Request,
    professor: dict,
    grade: GradeRequest,
    only_student: UUID | None = None,
) -> dict:
    if not ObjectId.is_valid(delivery_id):
        raise HTTPException(status_code=404, detail="Entrega no encontrada.")
    oid = ObjectId(delivery_id)
    delivery = await request.app.state.mongo_db.entregas.find_one({"_id": oid})
    if delivery is None:
        raise HTTPException(status_code=404, detail="Entrega no encontrada.")
    activity_id = UUID(delivery["actividad_id"])
    author_ids = [UUID(value) for value in delivery["coautores"]]
    if only_student is not None and only_student not in author_ids:
        raise HTTPException(status_code=422, detail="El estudiante no forma parte de esta entrega.")

    event_id = uuid4()
    async with request.app.state.postgres.connection() as connection:
        async with connection.transaction():
            cursor = await connection.execute(
                "SELECT curso_id FROM miraiacademy.actividad WHERE actividad_id = %s FOR UPDATE",
                (activity_id,),
            )
            activity = await cursor.fetchone()
            if activity is None:
                raise HTTPException(status_code=404, detail="La actividad de esta entrega ya no existe.")
            cursor = await connection.execute(
                "SELECT 1 FROM miraiacademy.profesor_curso WHERE profesor_id = %s AND curso_id = %s",
                (professor["usuario_id"], activity["curso_id"]),
            )
            if await cursor.fetchone() is None:
                raise HTTPException(status_code=403, detail="No estás asignado a este curso.")

            targets = [only_student] if only_student else author_ids
            for student_id in targets:
                await connection.execute(
                    """
                    INSERT INTO miraiacademy.calificacion
                        (estudiante_id, actividad_id, entrega_id, nota, observaciones, evaluado_por)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (estudiante_id, actividad_id) DO UPDATE
                    SET entrega_id = EXCLUDED.entrega_id,
                        nota = EXCLUDED.nota,
                        observaciones = EXCLUDED.observaciones,
                        evaluado_por = EXCLUDED.evaluado_por,
                        evaluado_en = CURRENT_TIMESTAMP
                    """,
                    (student_id, activity_id, str(oid), grade.nota, grade.observaciones, professor["usuario_id"]),
                )
            await add_event(
                connection,
                event_id,
                "calificacion.proyectar_mongo",
                "entrega",
                activity_id,
                {"entrega_id": delivery_id, "actividad_id": str(activity_id),
                 "coautores": [str(value) for value in author_ids]},
            )

    await process_available(
        request.app.state.postgres,
        request.app.state.neo4j,
        request.app.state.mongo_db,
        event_id=event_id,
    )
    sync_state = await event_status(request.app.state.postgres, event_id)
    return {
        "entrega_id": delivery_id,
        "actividad_id": str(activity_id),
        "nota_aplicada": str(grade.nota),
        "estudiantes_actualizados": [str(value) for value in targets],
        "sincronizacion_mongo": sync_state,
    }


@router.post("/entregas/{delivery_id}/calificar")
async def grade_team(
    delivery_id: str,
    payload: GradeRequest,
    request: Request,
    professor: Annotated[dict, Depends(require_profesor)],
):
    return await _grade_delivery(delivery_id, request, professor, payload)


@router.patch("/entregas/{delivery_id}/calificaciones/{student_id}")
async def grade_individual(
    delivery_id: str,
    student_id: UUID,
    payload: GradeRequest,
    request: Request,
    professor: Annotated[dict, Depends(require_profesor)],
):
    return await _grade_delivery(delivery_id, request, professor, payload, only_student=student_id)
