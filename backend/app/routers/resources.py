from datetime import datetime, timezone
from typing import Annotated
from urllib.parse import urlparse
from uuid import UUID, uuid4

from bson import ObjectId
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse
from psycopg.types.json import Jsonb

from app.dependencies.auth import get_current_user, require_profesor
from app.schemas.resources import ActivityCreate, ActivityResponse
from app.services.authorization import ensure_course_access, ensure_professor_assigned
from app.services.files import remove_saved_file, resolve_upload_path, save_upload
from app.services.outbox import add_event, event_status, process_available

router = APIRouter(tags=["materiales-y-actividades"])


@router.post("/cursos/{course_id}/materiales", status_code=status.HTTP_201_CREATED)
async def create_material(
    course_id: UUID,
    request: Request,
    professor: Annotated[dict, Depends(require_profesor)],
    titulo: str = Form(min_length=1, max_length=200),
    descripcion: str | None = Form(default=None),
    url: str | None = Form(default=None),
    archivo: UploadFile | None = File(default=None),
):
    await ensure_professor_assigned(request, professor["usuario_id"], course_id)
    clean_title = titulo.strip()
    if not clean_title:
        raise HTTPException(status_code=422, detail="El título no puede estar vacío.")
    if (archivo is None) == (url is None):
        raise HTTPException(status_code=422, detail="Adjunta un archivo o proporciona una URL, pero no ambos.")

    stored_file = None
    if archivo is not None:
        stored_file = await save_upload(archivo, course_id, "materiales", request.app.state.settings.upload_root)
        mongo_file = {key: value for key, value in stored_file.items() if not key.startswith("_")}
        document = {
            "curso_id": str(course_id),
            "creado_por_usuario_id": str(professor["usuario_id"]),
            "titulo": clean_title,
            "descripcion": descripcion,
            "tipo": "archivo",
            "archivo": mongo_file,
            "url": None,
            "creado_en": datetime.now(timezone.utc),
            "estado": "activo",
        }
    else:
        parsed = urlparse(url or "")
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise HTTPException(status_code=422, detail="La URL debe usar http o https.")
        document = {
            "curso_id": str(course_id),
            "creado_por_usuario_id": str(professor["usuario_id"]),
            "titulo": clean_title,
            "descripcion": descripcion,
            "tipo": "enlace",
            "archivo": None,
            "url": url,
            "creado_en": datetime.now(timezone.utc),
            "estado": "activo",
        }

    try:
        result = await request.app.state.mongo_db.materiales.insert_one(document)
    except Exception:
        remove_saved_file(stored_file.get("_filesystem_path") if stored_file else None)
        raise HTTPException(status_code=503, detail="No se pudo guardar el material en MongoDB.") from None
    document["_id"] = str(result.inserted_id)
    if stored_file:
        document["archivo"] = {key: value for key, value in stored_file.items() if not key.startswith("_")}
    return document


@router.get("/cursos/{course_id}/materiales")
async def list_materials(course_id: UUID, request: Request, user: Annotated[dict, Depends(get_current_user)]):
    await ensure_course_access(request, user, course_id)
    cursor = request.app.state.mongo_db.materiales.find(
        {"curso_id": str(course_id), "estado": "activo"},
        {"curso_id": 1, "titulo": 1, "descripcion": 1, "tipo": 1, "archivo": 1, "url": 1, "creado_en": 1},
    ).sort("creado_en", -1)
    materials = await cursor.to_list(length=100)
    for material in materials:
        material["_id"] = str(material["_id"])
    return materials


@router.get("/cursos/{course_id}/materiales/{material_id}/descargar")
async def download_material(
    course_id: UUID,
    material_id: str,
    request: Request,
    user: Annotated[dict, Depends(get_current_user)],
):
    await ensure_course_access(request, user, course_id)
    if not ObjectId.is_valid(material_id):
        raise HTTPException(status_code=404, detail="Material no encontrado.")
    material = await request.app.state.mongo_db.materiales.find_one({
        "_id": ObjectId(material_id), "curso_id": str(course_id), "estado": "activo", "tipo": "archivo"
    })
    if material is None:
        raise HTTPException(status_code=404, detail="Material no encontrado.")
    disk_path = resolve_upload_path(material["archivo"]["ruta_relativa"], request.app.state.settings.upload_root)
    if not disk_path.is_file():
        raise HTTPException(status_code=404, detail="El archivo ya no está disponible.")
    return FileResponse(
        disk_path,
        media_type=material["archivo"]["mime_type"],
        filename=material["archivo"]["nombre_original"],
    )


@router.post("/cursos/{course_id}/actividades", response_model=ActivityResponse, status_code=status.HTTP_201_CREATED)
async def create_activity(
    course_id: UUID,
    payload: ActivityCreate,
    request: Request,
    professor: Annotated[dict, Depends(require_profesor)],
):
    activity_id, event_id = uuid4(), uuid4()
    detail_doc = {
        "_id": str(activity_id),
        "instrucciones": payload.instrucciones,
        "recursos": [resource.model_dump(mode="json") for resource in payload.recursos],
        "rubrica": [
            {"criterio": item.criterio, "descripcion": item.descripcion, "maximo": float(item.maximo)}
            for item in payload.rubrica
        ],
        "actualizado_en": datetime.now(timezone.utc).isoformat(),
        "version": 1,
    }

    async with request.app.state.postgres.connection() as connection:
        async with connection.transaction():
            course_cursor = await connection.execute(
                "SELECT estado FROM miraiacademy.curso WHERE curso_id = %s FOR UPDATE", (course_id,)
            )
            course = await course_cursor.fetchone()
            if course is None:
                raise HTTPException(status_code=404, detail="Curso no encontrado.")
            if course["estado"] == "archivado":
                raise HTTPException(status_code=409, detail="No se pueden crear actividades en un curso archivado.")
            assigned = await connection.execute(
                "SELECT 1 FROM miraiacademy.profesor_curso WHERE profesor_id = %s AND curso_id = %s",
                (professor["usuario_id"], course_id),
            )
            if await assigned.fetchone() is None:
                raise HTTPException(status_code=403, detail="No estás asignado a este curso.")
            weighted = await connection.execute(
                "SELECT COALESCE(SUM(ponderacion), 0) AS total FROM miraiacademy.actividad WHERE curso_id = %s AND estado <> 'cerrada'",
                (course_id,),
            )
            total = (await weighted.fetchone())["total"]
            if total + payload.ponderacion > 100:
                raise HTTPException(status_code=409, detail="La ponderación activa del curso superaría 100.00%.")

            await connection.execute(
                """
                INSERT INTO miraiacademy.actividad (actividad_id, curso_id, titulo, fecha_limite, ponderacion, creado_por)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (activity_id, course_id, payload.titulo, payload.fecha_limite, payload.ponderacion, professor["usuario_id"]),
            )
            outbox_payload = {"_id": str(activity_id), **detail_doc}
            await add_event(
                connection, event_id, "actividad.detalle.mongo", "actividad", activity_id, outbox_payload
            )

    await process_available(
        request.app.state.postgres,
        request.app.state.neo4j,
        request.app.state.mongo_db,
        event_id=event_id,
    )
    state = await event_status(request.app.state.postgres, event_id)
    return ActivityResponse(
        actividad_id=activity_id,
        curso_id=course_id,
        titulo=payload.titulo,
        fecha_limite=payload.fecha_limite,
        ponderacion=payload.ponderacion,
        estado="borrador",
        estado_detalle_mongo="sincronizado" if state == "procesado" else "pendiente",
    )


@router.post("/actividades/{activity_id}/publicar")
async def publish_activity(
    activity_id: UUID,
    request: Request,
    professor: Annotated[dict, Depends(require_profesor)],
):
    async with request.app.state.postgres.connection() as connection:
        async with connection.transaction():
            cursor = await connection.execute(
                "SELECT curso_id, estado_detalle_mongo FROM miraiacademy.actividad WHERE actividad_id = %s FOR UPDATE",
                (activity_id,),
            )
            activity = await cursor.fetchone()
            if activity is None:
                raise HTTPException(status_code=404, detail="Actividad no encontrada.")
            assigned = await connection.execute(
                "SELECT 1 FROM miraiacademy.profesor_curso WHERE profesor_id = %s AND curso_id = %s",
                (professor["usuario_id"], activity["curso_id"]),
            )
            if await assigned.fetchone() is None:
                raise HTTPException(status_code=403, detail="No estás asignado a este curso.")
            if activity["estado_detalle_mongo"] != "sincronizado":
                raise HTTPException(status_code=409, detail="El detalle Mongo debe sincronizarse antes de publicar.")
            await connection.execute(
                "UPDATE miraiacademy.actividad SET estado = 'publicada', actualizado_en = CURRENT_TIMESTAMP WHERE actividad_id = %s",
                (activity_id,),
            )
    return {"actividad_id": str(activity_id), "estado": "publicada"}


@router.get("/cursos/{course_id}/actividades")
async def list_activities(course_id: UUID, request: Request, user: Annotated[dict, Depends(get_current_user)]):
    await ensure_course_access(request, user, course_id)
    async with request.app.state.postgres.connection() as connection:
        if user["rol"] == "estudiante":
            cursor = await connection.execute(
                "SELECT actividad_id, titulo, fecha_limite, ponderacion, estado, estado_detalle_mongo FROM miraiacademy.actividad WHERE curso_id = %s AND estado = 'publicada' ORDER BY creado_en",
                (course_id,),
            )
        else:
            cursor = await connection.execute(
                "SELECT actividad_id, titulo, fecha_limite, ponderacion, estado, estado_detalle_mongo FROM miraiacademy.actividad WHERE curso_id = %s ORDER BY creado_en",
                (course_id,),
            )
        rows = await cursor.fetchall()
    details = await request.app.state.mongo_db.actividades.find(
        {"_id": {"$in": [str(row["actividad_id"]) for row in rows]}}
    ).to_list(length=100)
    by_id = {doc["_id"]: doc for doc in details}
    return [
        {**row, "detalle": by_id.get(str(row["actividad_id"]))}
        for row in rows
    ]
