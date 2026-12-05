import asyncio
import logging
from datetime import datetime, timedelta, timezone
from itertools import combinations
from typing import Any
from uuid import UUID

from bson import ObjectId
from fastapi import FastAPI
from psycopg.types.json import Jsonb

logger = logging.getLogger(__name__)


async def add_event(connection, event_id: UUID, event_type: str, entity_type: str, entity_id: UUID, payload: dict):
    await connection.execute(
        """
        INSERT INTO miraiacademy.outbox_evento
            (evento_id, tipo_evento, entidad_tipo, entidad_id, payload)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (event_id, event_type, entity_type, entity_id, Jsonb(payload)),
    )


async def _claim(pool, event_id: UUID | None = None, limit: int = 20) -> list[dict[str, Any]]:
    async with pool.connection() as connection:
        async with connection.transaction():
            if event_id is not None:
                cursor = await connection.execute(
                    """
                    SELECT evento_id, tipo_evento, payload, intentos
                    FROM miraiacademy.outbox_evento
                    WHERE evento_id = %s AND estado = 'pendiente'
                    FOR UPDATE SKIP LOCKED
                    """,
                    (event_id,),
                )
            else:
                cursor = await connection.execute(
                    """
                    SELECT evento_id, tipo_evento, payload, intentos
                    FROM miraiacademy.outbox_evento
                    WHERE estado = 'pendiente' AND proximo_intento_en <= CURRENT_TIMESTAMP
                    ORDER BY creado_en
                    FOR UPDATE SKIP LOCKED
                    LIMIT %s
                    """,
                    (limit,),
                )
            events = await cursor.fetchall()
            for event in events:
                await connection.execute(
                    """
                    UPDATE miraiacademy.outbox_evento
                    SET estado = 'procesando', procesando_desde = CURRENT_TIMESTAMP,
                        intentos = intentos + 1
                    WHERE evento_id = %s
                    """,
                    (event["evento_id"],),
                )
                event["intentos"] += 1
    return events


async def _project_sql_event(pool, driver, mongo_db, event: dict[str, Any]) -> None:
    payload = event["payload"]
    event_type = event["tipo_evento"]
    if event_type in {"curso.temas.proyectar", "inscripcion.proyectar", "actividad.prerrequisito"}:
        async with driver.session() as session:
            if event_type == "curso.temas.proyectar":
                async def write_course_topics(tx, data):
                    result = await tx.run(
                        "MERGE (c:Curso {curso_id: $curso_id}) SET c.nombre = $nombre, c.slug = $slug",
                        curso_id=data["curso_id"], nombre=data["nombre"], slug=data["slug"],
                    )
                    await result.consume()
                    for theme in data["temas"]:
                        result = await tx.run(
                            """
                            MERGE (t:Tema {tema_id: $tema_id})
                            SET t.nombre = $nombre, t.slug = $slug
                            WITH t
                            MATCH (c:Curso {curso_id: $curso_id})
                            MERGE (c)-[:TRATA_SOBRE]->(t)
                            """,
                            curso_id=data["curso_id"], tema_id=theme["tema_id"],
                            nombre=theme["nombre"], slug=theme["slug"],
                        )
                        await result.consume()

                await session.execute_write(write_course_topics, payload)
            elif event_type == "inscripcion.proyectar":
                async def write_enrollment(tx, data):
                    result = await tx.run(
                        """
                        MERGE (s:Estudiante {usuario_id: $estudiante_id})
                        MERGE (c:Curso {curso_id: $curso_id})
                        MERGE (s)-[r:INSCRITO_EN]->(c)
                        SET r.estado = 'activa'
                        RETURN s.usuario_id AS estudiante_id
                        """,
                        estudiante_id=data["estudiante_id"], curso_id=data["curso_id"],
                    )
                    await result.consume()

                await session.execute_write(write_enrollment, payload)
            else:
                async def write_prerequisites(tx, data):
                    result = await tx.run(
                        "MATCH (p:Tema)-[r:PRERREQUISITO_DE]->(a:Tema {tema_id:$tema_id}) DELETE r",
                        tema_id=data["tema_id"],
                    )
                    await result.consume()
                    for prerequisite_id in data["prerrequisito_ids"]:
                        result = await tx.run(
                            """
                            MATCH (p:Tema {tema_id:$prerrequisito_id}), (a:Tema {tema_id:$tema_id})
                            MERGE (p)-[:PRERREQUISITO_DE]->(a)
                            """,
                            tema_id=data["tema_id"], prerrequisito_id=prerequisite_id,
                        )
                        await result.consume()

                await session.execute_write(write_prerequisites, payload)
        return

    if event_type == "actividad.detalle.mongo":
        mongo_doc = dict(payload)
        mongo_doc["actualizado_en"] = datetime.fromisoformat(mongo_doc["actualizado_en"])
        await mongo_db.actividades.replace_one({"_id": payload["_id"]}, mongo_doc, upsert=True)
        async with pool.connection() as connection:
            await connection.execute(
                "UPDATE miraiacademy.actividad SET estado_detalle_mongo = 'sincronizado', actualizado_en = CURRENT_TIMESTAMP WHERE actividad_id = %s",
                (UUID(payload["_id"]),),
            )
        return

    if event_type == "calificacion.proyectar_mongo":
        async with pool.connection() as connection:
            cursor = await connection.execute(
                """
                SELECT estudiante_id, nota, observaciones, evaluado_en
                FROM miraiacademy.calificacion
                WHERE actividad_id = %s AND estudiante_id = ANY(%s)
                ORDER BY estudiante_id
                """,
                (UUID(payload["actividad_id"]), [UUID(value) for value in payload["coautores"]]),
            )
            grades = await cursor.fetchall()
        grade_snapshot = {
            "actividad_id": payload["actividad_id"],
            "notas": [
                {
                    "estudiante_id": str(row["estudiante_id"]),
                    "nota": float(row["nota"]),
                    "observaciones": row["observaciones"],
                    "evaluado_en": row["evaluado_en"].isoformat(),
                }
                for row in grades
            ],
            "actualizado_en": datetime.now(timezone.utc).isoformat(),
        }
        result = await mongo_db.entregas.update_one(
            {"_id": ObjectId(payload["entrega_id"])},
            {"$set": {"calificaciones": grade_snapshot}},
        )
        if result.matched_count != 1:
            raise ValueError("La entrega Mongo no existe para actualizar su espejo de calificaciones.")
        return

    raise ValueError(f"Tipo de evento no soportado: {event_type}")


async def project_delivery(driver, mongo_db, delivery: dict[str, Any]) -> None:
    coauthors = sorted(set(delivery["coautores"]))
    delivery_id = str(delivery["_id"])
    async with driver.session() as session:
        async def write_collaborations(tx, data):
            result = await tx.run(
                "UNWIND $ids AS id MERGE (:Estudiante {usuario_id: id})",
                ids=data["coautores"],
            )
            await result.consume()
            for first, second in combinations(data["coautores"], 2):
                result = await tx.run(
                    """
                    MATCH (a:Estudiante {usuario_id:$first_id}), (b:Estudiante {usuario_id:$second_id})
                    MERGE (a)-[r:COLABORO_CON]-(b)
                    WITH r, $entrega_id AS entrega_id, coalesce(r.entrega_ids, []) AS ids
                    FOREACH (_ IN CASE WHEN entrega_id IN ids THEN [] ELSE [1] END |
                        SET r.entrega_ids = ids + entrega_id,
                            r.veces_colaborado = coalesce(r.veces_colaborado, 0) + 1
                    )
                    RETURN r.veces_colaborado AS veces_colaborado
                    """,
                    first_id=first, second_id=second, entrega_id=data["entrega_id"],
                )
                await result.consume()

        await session.execute_write(
            write_collaborations,
            {"coautores": coauthors, "entrega_id": delivery_id},
        )
    await mongo_db.entregas.update_one(
        {"_id": delivery["_id"], "version": delivery["version"]},
        {"$set": {
            "estado_grafo.estado": "sincronizado",
            "estado_grafo.actualizado_en": datetime.now(timezone.utc),
            "estado_grafo.version_proyectada": delivery["version"],
            "estado_grafo.ultimo_error": None,
        }, "$inc": {"estado_grafo.intentos": 1}},
    )


async def process_delivery_now(mongo_db, driver, delivery_id: ObjectId) -> str:
    delivery = await mongo_db.entregas.find_one({"_id": delivery_id})
    if delivery is None:
        return "error"
    try:
        await project_delivery(driver, mongo_db, delivery)
    except Exception as exc:
        logger.warning("No se pudo proyectar la entrega %s; queda pendiente", delivery_id)
        await mongo_db.entregas.update_one(
            {"_id": delivery_id, "version": delivery["version"], "estado_grafo.estado": "pendiente"},
            {"$set": {
                "estado_grafo.actualizado_en": datetime.now(timezone.utc),
                "estado_grafo.ultimo_error": str(exc)[:1000],
            }, "$inc": {"estado_grafo.intentos": 1}},
        )
        return "pendiente"
    return "sincronizado"


async def process_pending_deliveries(mongo_db, driver, limit: int = 25) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=30)
    cursor = mongo_db.entregas.find({
        "estado_grafo.estado": "pendiente",
        "estado_grafo.actualizado_en": {"$lte": cutoff},
    }).sort("entregado_en", 1).limit(limit)
    processed = 0
    async for delivery in cursor:
        try:
            await project_delivery(driver, mongo_db, delivery)
            processed += 1
        except Exception as exc:
            logger.warning("No se pudo proyectar la entrega %s; queda pendiente", delivery["_id"])
            await mongo_db.entregas.update_one(
                {"_id": delivery["_id"], "version": delivery["version"], "estado_grafo.estado": "pendiente"},
                {"$set": {
                    "estado_grafo.actualizado_en": datetime.now(timezone.utc),
                    "estado_grafo.ultimo_error": str(exc)[:1000],
                }, "$inc": {"estado_grafo.intentos": 1}},
            )
    return processed


async def _finish(pool, event: dict[str, Any], error: Exception | None = None) -> None:
    async with pool.connection() as connection:
        if error is None:
            await connection.execute(
                """
                UPDATE miraiacademy.outbox_evento
                SET estado = 'procesado', procesado_en = CURRENT_TIMESTAMP,
                    procesando_desde = NULL, ultimo_error = NULL
                WHERE evento_id = %s AND estado = 'procesando'
                """,
                (event["evento_id"],),
            )
            return

        delay_seconds = min(30 * (2 ** min(max(event["intentos"] - 1, 0), 5)), 900)
        await connection.execute(
            """
            UPDATE miraiacademy.outbox_evento
            SET estado = 'pendiente', procesando_desde = NULL,
                proximo_intento_en = CURRENT_TIMESTAMP + (%s * INTERVAL '1 second'),
                ultimo_error = %s
            WHERE evento_id = %s AND estado = 'procesando'
            """,
            (delay_seconds, str(error)[:1000], event["evento_id"]),
        )


async def process_available(pool, driver, mongo_db=None, event_id: UUID | None = None) -> int:
    try:
        events = await _claim(pool, event_id=event_id)
    except Exception:
        logger.exception("No se pudo reclamar el evento Outbox; permanecerá disponible para reintento")
        return 0
    processed = 0
    for event in events:
        try:
            await _project_sql_event(pool, driver, mongo_db, event)
        except Exception as exc:
            logger.warning("No se pudo proyectar evento %s; queda pendiente de reintento", event["evento_id"])
            try:
                await _finish(pool, event, exc)
            except Exception:
                logger.exception("No se pudo reprogramar el evento Outbox %s", event["evento_id"])
        else:
            try:
                await _finish(pool, event)
            except Exception:
                logger.exception("No se pudo marcar el evento Outbox %s como procesado", event["evento_id"])
            else:
                processed += 1
    return processed


async def event_status(pool, event_id: UUID) -> str:
    try:
        async with pool.connection() as connection:
            cursor = await connection.execute(
                "SELECT estado FROM miraiacademy.outbox_evento WHERE evento_id = %s",
                (event_id,),
            )
            event = await cursor.fetchone()
    except Exception:
        logger.exception("No se pudo consultar el estado del evento Outbox %s", event_id)
        return "pendiente"
    return event["estado"] if event else "pendiente"


async def run_outbox_worker(app: FastAPI) -> None:
    while True:
        try:
            async with app.state.postgres.connection() as connection:
                await connection.execute(
                    """
                    UPDATE miraiacademy.outbox_evento
                    SET estado = 'pendiente', procesando_desde = NULL,
                        proximo_intento_en = CURRENT_TIMESTAMP
                    WHERE estado = 'procesando'
                      AND procesando_desde < CURRENT_TIMESTAMP - INTERVAL '2 minutes'
                    """
                )
            await process_available(app.state.postgres, app.state.neo4j, app.state.mongo_db)
            await process_pending_deliveries(app.state.mongo_db, app.state.neo4j)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Error durante el ciclo del worker outbox")
        await asyncio.sleep(30)
