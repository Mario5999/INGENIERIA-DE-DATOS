"""Valida permisos, fechas vencidas y compensacion de archivos sin Mongo."""
from __future__ import annotations

import asyncio
import io
import json
import secrets
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from fastapi import HTTPException
from starlette.datastructures import UploadFile
from starlette.requests import Request
from psycopg import connect
from pwdlib import PasswordHash

from app.core.config import get_settings
from app.routers import resources
from validar_fase4 import api, expect, login, seed_staff
from validar_incremento2 import assert_status, create_student, multipart, new_course

ROOT = Path(__file__).resolve().parents[2]
BASE_URL = "http://127.0.0.1:8000"
results: list[str] = []


def record(message: str) -> None:
    print(message, flush=True)
    results.append(message)


def seed_unassigned_professor(run_id: str, settings) -> tuple[str, str]:
    email, password, user_id = f"borde-profesor-ajeno-{run_id}@example.com", secrets.token_urlsafe(24), uuid4()
    hashed = PasswordHash.recommended().hash(password)
    with connect(settings.postgres_dsn.get_secret_value()) as connection:
        role_id = connection.execute("SELECT rol_id FROM miraiacademy.rol WHERE nombre='Profesor'").fetchone()[0]
        connection.execute(
            "INSERT INTO miraiacademy.usuario (usuario_id, rol_id, correo, password_hash) VALUES (%s,%s,%s,%s)",
            (user_id, role_id, email, hashed),
        )
        connection.execute(
            "INSERT INTO miraiacademy.profesor (usuario_id,nombre,apellido) VALUES (%s,%s,%s)",
            (user_id, "Profesor", "Sin Asignacion"),
        )
    return email, password


async def verify_file_compensation() -> None:
    class FailingMaterials:
        async def insert_one(self, _document):
            raise RuntimeError("Mongo simulado no disponible")

    with tempfile.TemporaryDirectory(prefix="borde-uploads-", dir=ROOT / "Implementacion" / "evidencia") as tmp:
        root = Path(tmp)
        app = SimpleNamespace(state=SimpleNamespace(
            settings=SimpleNamespace(upload_root=root),
            mongo_db=SimpleNamespace(materiales=FailingMaterials()),
        ))
        request = Request({"type": "http", "method": "POST", "path": "/", "headers": [], "app": app})

        async def allow_course(_request, _user_id, _course_id):
            return None

        upload = UploadFile(file=io.BytesIO(b"%PDF-1.4\nmock\n%%EOF"), filename="prueba.pdf", headers={"content-type": "application/pdf"})
        with __import__("unittest.mock", fromlist=["patch"]).patch.object(resources, "ensure_professor_assigned", allow_course):
            try:
                await resources.create_material(
                    uuid4(), request, {"usuario_id": uuid4()}, "Material de compensacion", None, None, upload
                )
            except HTTPException as exc:
                if exc.status_code != 503:
                    raise RuntimeError(f"Mongo simulado debio producir 503; produjo {exc.status_code}")
            else:
                raise RuntimeError("Se esperaba el fallo simulado de MongoDB")
        leftovers = [path for path in root.rglob("*") if path.is_file()]
        if leftovers:
            raise RuntimeError(f"Quedaron archivos huerfanos: {leftovers}")


def main() -> None:
    settings = get_settings()
    run_id = uuid4().hex[:12]
    admin_email, admin_password, teacher_email, teacher_password = seed_staff(settings, run_id)
    admin_token, teacher_token = login(admin_email, admin_password), login(teacher_email, teacher_password)
    other_email, other_password = seed_unassigned_professor(run_id, settings)
    other_professor_token = login(other_email, other_password)

    code, theme = api("POST", "/temas", {"nombre": f"Borde Seguridad {run_id}"}, token=admin_token)
    assert_status(code, 201, theme, "crear tema para pruebas de borde")
    course = new_course(admin_token, teacher_token, run_id, "Borde Curso", theme["tema_id"])
    student_email, student_password, student, student_token = create_student(run_id, "borde")
    code, _ = api("POST", f"/cursos/{course['curso_id']}/inscribir", token=student_token)
    assert_status(code, 200, _, "inscribir estudiante de borde")

    code, denied = api("POST", "/cursos", {"nombre": f"No autorizado {run_id}", "tema_ids": [theme["tema_id"]]}, token=student_token)
    assert_status(code, 403, denied, "estudiante creando curso")

    code, activity = api("POST", f"/cursos/{course['curso_id']}/actividades", {
        "titulo": f"Actividad de borde {run_id}", "ponderacion": "10.00", "instrucciones": "Prueba de permisos y fecha"
    }, token=teacher_token)
    assert_status(code, 201, activity, "crear actividad de borde")
    code, _ = api("POST", f"/actividades/{activity['actividad_id']}/publicar", token=teacher_token)
    assert_status(code, 200, _, "publicar actividad de borde")
    code, delivery = multipart(
        f"/actividades/{activity['actividad_id']}/entregas",
        {"coautores": json.dumps([student["usuario_id"]]), "contenido": "Entrega usada para validar permisos"},
        student_token,
    )
    assert_status(code, 201, delivery, "crear entrega para pruebas de calificacion")
    code, denied = api("POST", f"/entregas/{delivery['entrega_id']}/calificar", {"nota": "8.00"}, token=student_token)
    assert_status(code, 403, denied, "estudiante calificando entrega")
    code, denied = api("POST", f"/entregas/{delivery['entrega_id']}/calificar", {"nota": "8.00"}, token=other_professor_token)
    assert_status(code, 403, denied, "profesor no asignado calificando entrega")
    record("PASS permisos negativos: estudiante no crea cursos ni califica; profesor ajeno no califica (403).")

    code, expired = api("POST", f"/cursos/{course['curso_id']}/actividades", {
        "titulo": f"Actividad vencida {run_id}", "fecha_limite": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),
        "ponderacion": "10.00", "instrucciones": "Debe rechazar entregas"
    }, token=teacher_token)
    assert_status(code, 201, expired, "crear actividad vencida")
    code, _ = api("POST", f"/actividades/{expired['actividad_id']}/publicar", token=teacher_token)
    assert_status(code, 200, _, "publicar actividad vencida")
    code, denied = multipart(
        f"/actividades/{expired['actividad_id']}/entregas",
        {"coautores": json.dumps([student["usuario_id"]]), "contenido": "Entrega fuera de plazo"},
        student_token,
    )
    assert_status(code, 422, denied, "entrega con fecha vencida")
    record("PASS fecha limite vencida: la API rechaza la entrega con HTTP 422.")

    asyncio.run(verify_file_compensation())
    record("PASS compensacion Mongo simulado: archivo escrito antes del fallo fue eliminado del disco.")
    evidence = "\n".join([f"Validacion de borde Fase 4: {datetime.now().astimezone().isoformat(timespec='seconds')}", *results, ""])
    output = ROOT / "Implementacion" / "evidencia" / "borde_fase4_smoke.txt"
    output.write_text(evidence, encoding="utf-8")
    print(f"Evidencia guardada en {output.relative_to(ROOT)}")


results: list[str] = []
if __name__ == "__main__":
    main()
