# Aporte 1 — Analítica y ML en DuoBot Estudiantes

## Entregables

- `ml/train_clustering.py`: K-Means (semilla 42, métricas + parámetros persistidos).
- `ml/train_risk.py`: regresión logística (semilla 42, evaluación estratificada + métricas + parámetros).
- `services/mcp-estudiantes/app/tools/analytics.py`: registra tres herramientas MCP autenticadas.
- `services/mcp-estudiantes/tests/test_analytics_tools.py`: casos válido, sin token, plan free, entrada inválida y sin datos para **cada herramienta**, más escenarios de privacidad.
- `services/mcp-estudiantes/tests/test_ml_training.py`: métricas idénticas en dos entrenamientos con igual CSV y semilla.
- `docs/FICHA_MODELOS_ESTUDIANTES.md`: ficha corta con variables, métricas y límites.

## Requisitos

Python 3.12. Instalar `services/mcp-estudiantes/requirements-dev.txt` en un ambiente virtual para utilizar API, MongoDB y pruebas.

Desde **la raíz** del repositorio (`DuoBot-Campus`), los scripts de entrenamiento se ejecutan con:

```powershell
python data/seed/estudiantes/generate_students.py
python ml/train_clustering.py
python ml/train_risk.py
```

Por seguridad, `data/raw/` no se versiona. El servidor ya incluye `*_parameters.json` y `*_metrics.json` generados con el conjunto sintético reproducible. Los archivos `.joblib` son opcionales y permanecen ignorados por Git.

Para cargar el dataset en MongoDB local (con MongoDB encendido):

```powershell
python data/seed/estudiantes/seed_students.py
```

Para ejecutar las pruebas desde el proyecto Estudiantes:

```powershell
cd services/mcp-estudiantes
python -m pip install -r requirements-dev.txt
python -m pytest -q tests/test_analytics_tools.py tests/test_ml_training.py
```

## Herramientas MCP (ruta `/mcp`)

| Herramienta | Parámetros | Acceso | Resultado |
| --- | --- | --- | --- |
| `generate_chart` | `indicador`, `agrupacion`, `tipo` | Token válido (free y premium) | Especificación de gráfica compatible con el chat (`chart`) |
| `run_clustering` | `k` entero entre 2 y 8 | **Premium** | Conteo y promedios por cluster, semilla, silhouette |
| `predict_risk` | `student_id` entero positivo | **Premium** | Score ilustrativo (0-1) y banda de riesgo, solo sintéticos activos |

Combinaciones aceptadas de `generate_chart`:

- `indicador`: `student_count`, `average_grade`, `average_attendance`, `average_failed_subjects`.
- `agrupacion`: `career`, `semester`, `enrollment_year`, `academic_status`.
- `tipo`: `bar`, `line`, `pie`, `scatter`.
- `pie` únicamente para conteos de estudiantes. `line` y `scatter` solo para agrupaciones numéricas (`semester` o `enrollment_year`).

Ejemplos de argumentos (para el cliente MCP/chat, **no URLs HTTP independientes**):

```json
{"indicador":"average_grade","agrupacion":"semester","tipo":"bar"}
{"k":3}
{"student_id":100001}
```

Los errores de autenticación (`authentication_required`), suscripción (`premium_required`), validación de parámetros y ausencia de datos se prueban desde el protocolo MCP. No hay secretos de producción incluidos.
