# Mirai Academy — Entrega técnica

Plataforma académica MVP con PostgreSQL, MongoDB y Neo4j, API FastAPI y una interfaz HTML/CSS/JavaScript servida por la API.

## Estado del proyecto

Las Fases 0–7 están completadas según el plan de trabajo. El profesor aprobó formalmente la Fase 5 y el desarrollo técnico; la matriz de validación integral y sus límites están en [`Implementacion/evidencia/fase6_integral.txt`](Implementacion/evidencia/fase6_integral.txt). El recorrido de UI y las capturas están en `Implementacion/evidencia/fase5_browser_smoke.txt` y `Implementacion/evidencia/fase5_capturas/`.

El informe consolidado para entrega está en [`Entregables/Informe_Final_MiraiAcademy.pdf`](Entregables/Informe_Final_MiraiAcademy.pdf). Su fuente HTML y el generador reproducible están en `Entregables/`.

## Inicio rápido en Windows

Requisitos: Docker Desktop en ejecución, Python 3.12+, PowerShell y Node.js solo si se ejecutan los validadores del navegador.

1. Desde la raíz del proyecto, prepara configuración local:

   ```powershell
   Copy-Item Implementacion/.env.example Implementacion/.env
   ```

   Para una máquina distinta, reemplaza los valores locales de `Implementacion/.env`; no compartas ese archivo. `.env` y las credenciales demo están excluidos de Git.

2. Levanta las tres bases:

   ```powershell
   docker compose --env-file Implementacion/.env up -d --wait --wait-timeout 240
   ```

3. Aplica/verifica constraints y captura evidencia física:

   ```powershell
   ./Implementacion/evidencia/capturar_fase3.ps1
   ```

4. En otra terminal, instala y ejecuta la API:

   ```powershell
   python -m venv backend/.venv
   backend/.venv/Scripts/python.exe -m pip install -e ./backend
   backend/.venv/Scripts/python.exe backend/run.py
   ```

5. En una tercera terminal, carga los datos demo **una sola vez por entorno limpio**:

   ```powershell
   backend/.venv/Scripts/python.exe Implementacion/evidencia/seed_demo.py
   ```

   El seed es aditivo, no borra datos y escribe las contraseñas aleatorias en `Implementacion/evidencia/demo_access.local.txt`. No lo repitas sobre el mismo entorno si quieres evitar duplicados.

6. Abre `http://127.0.0.1:8000/`. `http://127.0.0.1:8000/docs` abre Swagger UI y `http://127.0.0.1:8000/health/ready` comprueba los tres motores.

## Servicios y persistencia

| Servicio | Puerto local | Persistencia |
|---|---:|---|
| PostgreSQL 16 | 5433 | volumen `miraiacademy_postgres_data` |
| MongoDB 8 | 27018 | volumen `miraiacademy_mongo_data` |
| Neo4j 5 Community (Browser) | 7475 | volumen `miraiacademy_neo4j_data` |
| Neo4j Bolt | 7688 | mismo volumen Neo4j |
| FastAPI | 8000 | se ejecuta en el host con `backend/run.py` |
| Archivos cargados | local `uploads/` | carpeta del host; preparar respaldo/persistencia para otro despliegue |

Los puertos de las bases se enlazan a `127.0.0.1`; no se exponen a la red. Esta configuración documenta el entorno local de evaluación, **no un despliegue público de producción**. Un despliegue externo requiere TLS, secretos gestionados, política de backups/restauración para bases y `uploads/`, y revisión de privacidad, límites y alertas.

## Detener y reiniciar

`Ctrl+C` detiene la API. Para detener contenedores sin borrar los datos:

```powershell
docker compose --env-file Implementacion/.env down
```

`docker compose down -v` elimina permanentemente los tres volúmenes. Úsalo únicamente al preparar una demo limpia y si aceptas perder los datos locales actuales; luego vuelve a levantar motores y ejecuta el seed exactamente una vez.

## Validación y evidencias

- Fase 3, esquemas y constraints: `Implementacion/evidencia/postgresql.txt`, `mongodb.txt`, `neo4j_constraints.txt`, `neo4j_indexes.txt`.
- Fase 4, fallo parcial y Outbox: `Implementacion/evidencia/fase4_smoke.txt`.
- API integrada: `Implementacion/evidencia/incremento2_smoke.txt`.
- Casos negativos: `Implementacion/evidencia/borde_fase4_smoke.txt`.
- Interfaz por rol/responsive: `Implementacion/evidencia/fase5_browser_smoke.txt` y `fase5_capturas/`.
- Validación integral y tiempos locales exploratorios: `Implementacion/evidencia/fase6_integral.txt`.
- Guion de exposición y respuestas: [`Contexto/plan_fase5_interfaz_demo.md`](Contexto/plan_fase5_interfaz_demo.md).

Los scripts `validar_fase4.py`, `validar_incremento2.py`, `validar_borde_fase4.py` y `validar_ui_browser.mjs` crean datos locales; el validador de Fase 4 detiene y vuelve a iniciar Neo4j para simular la caída. No ejecutarlos durante la presentación.

## Arquitectura y reglas principales

- PostgreSQL es fuente maestra de identidad y datos académicos/transaccionales, con Outbox transaccional para sus proyecciones.
- MongoDB conserva materiales, metadatos y entregas grupales; el estado `estado_grafo` habilita reintento de la proyección de coautoría.
- Neo4j soporta recomendaciones y relaciones `INTERESADO_EN`, `DOMINA_TEMA`, `PRERREQUISITO_DE` y `COLABORO_CON`; las entidades maestras se proyectan con IDs estables y `MERGE`.
- Calificaciones oficiales se guardan por estudiante/actividad en PostgreSQL; la nota común se aplica en una transacción y se permite ajuste individual.
- La autenticación usa JWT Bearer, hash Argon2 y verificación de estado/rol desde SQL.

Para el detalle de tablas, colecciones, constraints, límites de archivos, permisos y rutas consulta [`Implementacion/README.md`](Implementacion/README.md) y [`backend/README.md`](backend/README.md). El plan de fases está en [`Contexto/plan_trabajo_miraiacademy.md`](Contexto/plan_trabajo_miraiacademy.md).
