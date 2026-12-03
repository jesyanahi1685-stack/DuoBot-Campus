# Ficha breve: modelos de DuoBot Estudiantes (Aporte 1)

**Uso:** demostración universitaria con **5,000 estudiantes sintéticos**, generados con semilla 42; corte histórico: **31 de diciembre de 2025**. **No** usar en decisiones reales sobre estudiantes.

| Modelo | Método y variables | Métricas reproducibles | Límites |
| --- | --- | --- | --- |
| Agrupación | K-Means (`k` configurable de 2 a 8). Promedio previo/actual, asistencia, materias reprobadas e inscritas, horas de estudio, beca y trabajo. Normalización StandardScaler. | Entrenado con `k=3` y semilla 42: *silhouette* **0.14678** y Davies–Bouldin **2.09132**. Grupos de entrenamiento: 1,677 / 1,734 / 1,589. | Separación débil (silhouette bajo); los grupos no representan perfiles clínicos ni determinan acciones. Un `k` diferente recalcula segmentos y métricas a partir de los datos disponibles en MongoDB. |
| Riesgo de deserción | Regresión logística. Mismas 8 variables; clases históricas **Graduado** / **Desertor**. Excluye **Activo** de entrenamiento porque su resultado futuro es desconocido. | División estratificada 80/20, semilla 42. Prueba n=658: **ROC-AUC 0.77152**. Umbral de clasificación **0.20** para privilegiar sensibilidad; véase el JSON de métricas para precisión, recall, F1 y matriz de confusión. | Validación solo interna y sintética; variables medidas al corte no constituyen una predicción prospectiva validada. Probabilidades y niveles son **ilustrativos**, nunca una decisión automática. |

**Variables:** `previous_average`, `current_average`, `attendance_rate`, `subjects_failed`, `study_hours`, `subjects_enrolled`, `scholarship`, `employment_status`.

**Datos excluidos intencionalmente:** `academic_status`, `exit_date`, nombre, correo, `student_id` y fechas: no se usan como predictores. El ID únicamente localiza registros sintéticos en MongoDB.

**Reproducibilidad:** `python data/seed/estudiantes/generate_students.py`; `python ml/train_clustering.py`; `python ml/train_risk.py` desde la raíz. Los scripts guardan parámetros portables (`*_parameters.json`), métricas (`*_metrics.json`) y artefactos opcionales de entrenamiento (`*.joblib`) en `services/mcp-estudiantes/models_ml/`. El servidor utiliza **JSON de parámetros**, no deserializa archivos `joblib` provenientes de usuarios. Las métricas se obtuvieron con scikit-learn 1.9.1 y numpy 2.3.4; pueden variar marginalmente con otras versiones.

**Privacidad:** todas las herramientas exigen token válido. `generate_chart` agrupa cohortes y oculta las menores de 10 alumnos. `run_clustering(k)` requiere plan premium y devuelve solamente grupos de 10 o más; `predict_risk(student_id)` requiere premium y devuelve únicamente ID, puntaje y categoría sobre un alumno *sintético activo*. El plan proviene de la base de datos del servidor, no del argumento de la herramienta ni del JWT.

**Límites técnicos:** máximo de 5,000 documentos en `run_clustering`; no hay entrenamiento automático en producción; la aplicación requiere que el conjunto sintético se haya cargado a MongoDB. Si falta, devuelve `no_data` / `mongo_unavailable`. Si hay datos incompletos, devuelve `invalid_data`, sin inventar resultados. No es un sistema de identificación ni de asignación automática de apoyos académicos.
