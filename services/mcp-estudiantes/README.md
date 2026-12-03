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


## Aporte 1: análisis, gráficas y modelos de estudiantes

Las herramientas MCP `generate_chart` (con JWT), `run_clustering(k)` y `predict_risk(student_id)` (ambas premium) se registran en `app/tools/analytics.py`.
Su uso, entrenamiento con semilla fija, pruebas y restricciones están en [docs/APORTE1_ESTUDIANTES.md](../../docs/APORTE1_ESTUDIANTES.md) y [la ficha de modelos](../../docs/FICHA_MODELOS_ESTUDIANTES.md).
La salida `chart` es compatible con el formato de gráficas que ya entiende el chat.
