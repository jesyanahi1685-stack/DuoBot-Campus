# mcp-estudiantes

Servicio FastAPI + servidor MCP de DuoBot Campus (Estudiantes).

```
app/
  main.py      # FastAPI + FastMCP (/health, /mcp)
  config.py    # variables de entorno
  auth.py      # validacion del JWT de Supabase
  db.py        # Postgres (SQLAlchemy) + MongoDB
  models/      # modelos SQLAlchemy (BD 1)
  tools/       # herramientas MCP (una por archivo)
alembic/       # migraciones
models_ml/     # modelos entrenados (joblib)
tests/
```

Migraciones: `alembic revision --autogenerate -m "mensaje"` y `alembic upgrade head`.

## Historial de conversaciones

Las rutas de historial requieren el token de la cuenta propietaria.

- `GET /conversations` devuelve hasta 50 conversaciones con los campos `id`, `title`, `updated_at` y `pinned`. Las fijadas aparecen primero y, en cada grupo, las más recientes aparecen arriba.
- `PATCH /conversations/{id}` acepta `title` (1–60 caracteres después de recortar espacios), `pinned` (booleano) o ambos. Devuelve la conversación actualizada con los mismos campos que el listado.
- `DELETE /conversations/{id}` elimina la conversación y sus mensajes, y devuelve un estado 204.

Una conversación inexistente o de otra cuenta devuelve un estado 404.

## Aporte 1: análisis, gráficas y modelos de estudiantes

Las herramientas MCP `generate_chart` (con JWT), `run_clustering(k)` y `predict_risk(student_id)` (ambas premium) se registran en `app/tools/analytics.py`.
Su uso, entrenamiento con semilla fija, pruebas y restricciones están en [docs/APORTE1_ESTUDIANTES.md](../../docs/APORTE1_ESTUDIANTES.md) y [la ficha de modelos](../../docs/FICHA_MODELOS_ESTUDIANTES.md).
La salida `chart` es compatible con el formato de gráficas que ya entiende el chat.
