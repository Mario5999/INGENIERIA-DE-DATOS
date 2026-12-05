"""Carga datos de demostracion sin borrar bases ni volumenes existentes.

Uso: backend/.venv/Scripts/python.exe Implementacion/evidencia/seed_demo.py
Requiere los tres motores, la API en 127.0.0.1:8000 y backend/.venv.
"""
from __future__ import annotations

import json
import secrets
from pathlib import Path
from uuid import uuid4

from psycopg import connect
from pwdlib import PasswordHash

from app.core.config import get_settings
from validar_fase4 import api, login, seed_staff
from validar_incremento2 import assert_status, create_student, multipart

ROOT = Path(__file__).resolve().parents[2]


def create_professor(settings, suffix: str) -> tuple[str, str]:
    email, password, user_id = f"demo-profesor-{suffix}@example.com", secrets.token_urlsafe(20), uuid4()
    with connect(settings.postgres_dsn.get_secret_value()) as connection:
        role_id = connection.execute("SELECT rol_id FROM miraiacademy.rol WHERE nombre='Profesor'").fetchone()[0]
        connection.execute(
            "INSERT INTO miraiacademy.usuario (usuario_id,rol_id,correo,password_hash) VALUES (%s,%s,%s,%s)",
            (user_id, role_id, email, PasswordHash.recommended().hash(password)),
        )
        connection.execute(
            "INSERT INTO miraiacademy.profesor (usuario_id,nombre,apellido) VALUES (%s,%s,%s)",
            (user_id, "Elena", "Montes"),
        )
    return email, password


def main() -> None:
    settings = get_settings()
    run_id = uuid4().hex[:6]
    admin_email, admin_password, prof1_email, prof1_password = seed_staff(settings, run_id)
    prof2_email, prof2_password = create_professor(settings, run_id)
    admin_token = login(admin_email, admin_password)
    prof1_token, prof2_token = login(prof1_email, prof1_password), login(prof2_email, prof2_password)

    topics = {}
    for key, name in (("python", "Fundamentos de Python"), ("grafo", "Bases de datos de grafos"), ("ia", "Inteligencia artificial aplicada")):
        code, item = api("POST", "/temas", {"nombre": f"{name} {run_id}", "descripcion": f"Tema oficial de demostracion: {name}."}, token=admin_token)
        assert_status(code, 201, item, f"crear tema {name}")
        topics[key] = item
    for professor_id, ids in ((prof1_email, [topics["grafo"]["tema_id"]]), (prof2_email, [topics["ia"]["tema_id"]])):
        users = api("GET", "/admin/usuarios", token=admin_token)[1]
        user = next(row for row in users if row["correo"] == professor_id)
        code, _ = api("PUT", f"/profesores/{user['usuario_id']}/temas", {"tema_ids": ids}, token=admin_token)
        assert_status(code, 200, _, "asignar especialidad")
    code, _ = api("PUT", f"/temas/{topics['python']['tema_id']}/prerrequisitos", {"prerrequisito_ids": []}, token=admin_token)
    assert_status(code, 200, _, "inicializar tema base")
    code, _ = api("PUT", f"/temas/{topics['ia']['tema_id']}/prerrequisitos", {"prerrequisito_ids": [topics['python']['tema_id']]}, token=admin_token)
    assert_status(code, 200, _, "crear prerrequisito")

    courses = []
    for token, name, topic in ((prof1_token, "Laboratorio de Grafos", topics["grafo"]), (prof2_token, "IA para el Aula", topics["ia"])):
        code, course = api("POST", "/cursos", {"nombre": f"{name} {run_id}", "descripcion": "Curso de demostracion de MiraiAcademy.", "tema_ids": [topic["tema_id"]]}, token=token)
        assert_status(code, 201, course, "crear curso demo")
        code, published = api("POST", f"/cursos/{course['curso_id']}/publicar", token=token)
        assert_status(code, 200, published, "publicar curso demo")
        code, material = multipart(f"/cursos/{course['curso_id']}/materiales", {"titulo": "Lectura inicial", "descripcion": "Recurso web de ejemplo", "url": "https://www.postgresql.org/docs/"}, token)
        assert_status(code, 201, material, "crear material demo")
        courses.append(course)

    students = []
    for suffix in ("ana", "bruno", "camila", "diego"):
        email, password, user, token = create_student(run_id, suffix)
        students.append((email, password, user, token))
        code, _ = api("POST", f"/cursos/{courses[0]['curso_id']}/inscribir", token=token)
        assert_status(code, 200, _, "inscribir estudiante demo")
    for course_topic in (topics["python"], topics["ia"]):
        code, _ = api("PUT", "/estudiantes/me/intereses", {"tema_ids": [course_topic["tema_id"]]}, token=students[0][3])
        assert_status(code, 200, _, "asignar intereses demo")

    code, activity = api("POST", f"/cursos/{courses[0]['curso_id']}/actividades", {
        "titulo": "Proyecto: mapa de conocimiento", "ponderacion": "30.00",
        "instrucciones": "Construyan en equipo un peque?o mapa de conceptos y relaciones.",
        "rubrica": [{"criterio": "Claridad del modelo", "maximo": 10}],
    }, token=prof1_token)
    assert_status(code, 201, activity, "crear actividad demo")
    code, _ = api("POST", f"/actividades/{activity['actividad_id']}/publicar", token=prof1_token)
    assert_status(code, 200, _, "publicar actividad demo")
    delivery_fields = {"coautores": json.dumps([students[0][2]["usuario_id"], students[1][2]["usuario_id"]]), "contenido": "Propuesta de grafo de conocimiento sobre aprendizaje colaborativo."}
    code, delivery = multipart(f"/actividades/{activity['actividad_id']}/entregas", delivery_fields, students[0][3])
    assert_status(code, 201, delivery, "entrega demo en equipo")

    credentials = [
        "MiraiAcademy ? accesos locales de demostracion",
        "No subir este archivo a Git ni reutilizar estas cuentas fuera del entorno local.",
        f"Administrador: {admin_email} | {admin_password}",
        f"Profesores: {prof1_email} | {prof1_password}; {prof2_email} | {prof2_password}",
        *[f"Estudiante {index+1}: {email} | {password}" for index, (email, password, _, _) in enumerate(students)],
        "Datos creados en PostgreSQL, MongoDB y Neo4j. El script es aditivo; no borra bases ni volumenes.",
    ]
    output = ROOT / "Implementacion" / "evidencia" / "demo_access.local.txt"
    output.write_text("\n".join(credentials) + "\n", encoding="utf-8")
    print(json.dumps({"estado": "ok", "temas": len(topics), "cursos": len(courses), "estudiantes": len(students), "entrega_grupal": delivery["entrega_id"], "accesos_locales": str(output.relative_to(ROOT))}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
