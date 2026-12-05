# Herramientas MCP de DuoBot Campus

Generado por `scripts/gen_mcp_docs.py` a partir de `tools/list` y `_meta.duobot` v1.

## mcp-admin

### `detect_anomalies`

Señala gastos atípicos en indicadores sintéticos. Requiere rol admin y plan Premium.

        Usa un año histórico y, opcionalmente, el código de dos caracteres o el nombre oficial de una carrera.
        Las alertas exploran desviaciones y requieren revisión financiera.

| Autenticación | Perfil requerido | Rol requerido | Planes permitidos |
|---|---|---|---|
| `jwt` | Sí | `admin` | `premium` |

#### Parámetros de entrada

| Parámetro | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `career` | string \| null | No | — |
| `year` | integer | Sí | — |

<details>
<summary>Esquema de entrada y restricciones</summary>

```json
{
  "additionalProperties": false,
  "properties": {
    "career": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Career"
    },
    "year": {
      "maximum": 2025,
      "minimum": 2014,
      "title": "Year",
      "type": "integer"
    }
  },
  "required": [
    "year"
  ],
  "title": "detect_anomaliesArguments",
  "type": "object"
}
```

</details>

#### Errores declarados

| Código | Descripción |
|---|---|
| `authentication_required` | Falta el JWT o es inválido o vencido. |
| `career_not_found` | El código o nombre oficial de la carrera no existe. |
| `data_invalid` | Los indicadores contienen datos malformados. |
| `model_unavailable` | El modelo correspondiente falta o es inválido. |
| `mongo_query_failed` | Falló la consulta de indicadores. |
| `mongo_unavailable` | MongoDB no está disponible. |
| `permission_denied` | El perfil no existe o carece del rol requerido. |
| `premium_required` | Se requiere el plan Premium. |
| `profile_unavailable` | No se pudo comprobar el perfil. |

### `forecast_demand`

Pronostica solicitudes sintéticas de una carrera desde el corte del dataset.

        Requiere rol admin y plan Premium. Usa el código de dos caracteres o el nombre oficial
        de la carrera y un horizonte de 1 a 12 meses. El corte puede diferir de la fecha actual.

| Autenticación | Perfil requerido | Rol requerido | Planes permitidos |
|---|---|---|---|
| `jwt` | Sí | `admin` | `premium` |

#### Parámetros de entrada

| Parámetro | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `career` | string | Sí | — |
| `months` | integer | Sí | — |

<details>
<summary>Esquema de entrada y restricciones</summary>

```json
{
  "additionalProperties": false,
  "properties": {
    "career": {
      "title": "Career",
      "type": "string"
    },
    "months": {
      "maximum": 12,
      "minimum": 1,
      "title": "Months",
      "type": "integer"
    }
  },
  "required": [
    "career",
    "months"
  ],
  "title": "forecast_demandArguments",
  "type": "object"
}
```

</details>

#### Errores declarados

| Código | Descripción |
|---|---|
| `authentication_required` | Falta el JWT o es inválido o vencido. |
| `career_not_found` | El código o nombre oficial de la carrera no existe. |
| `data_invalid` | Los indicadores contienen datos malformados. |
| `model_data_mismatch` | El corte o los rezagos difieren del modelo aprobado. |
| `model_unavailable` | El modelo correspondiente falta o es inválido. |
| `mongo_query_failed` | Falló la consulta de indicadores. |
| `mongo_unavailable` | MongoDB no está disponible. |
| `permission_denied` | El perfil no existe o carece del rol requerido. |
| `premium_required` | Se requiere el plan Premium. |
| `profile_unavailable` | No se pudo comprobar el perfil. |

### `generate_chart`

Grafica indicadores sintéticos. Requiere rol admin, plan Free o Premium.

        Agrupa por month con bar, line o scatter y una carrera opcional. Agrupa por career
        con bar o pie y un mes opcional. Usa un código de dos caracteres o un nombre oficial.
        Para inventarios anuales usa el cierre de diciembre. Los grupos incompletos se omiten.

| Autenticación | Perfil requerido | Rol requerido | Planes permitidos |
|---|---|---|---|
| `jwt` | Sí | `admin` | `free`, `premium` |

#### Parámetros de entrada

| Parámetro | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `career` | string \| null | No | — |
| `chart_type` | string | Sí | — |
| `group_by` | string | Sí | — |
| `indicator` | string | Sí | — |
| `month` | integer \| null | No | — |
| `year` | integer | Sí | — |

<details>
<summary>Esquema de entrada y restricciones</summary>

```json
{
  "additionalProperties": false,
  "properties": {
    "career": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Career"
    },
    "chart_type": {
      "enum": [
        "bar",
        "line",
        "scatter",
        "pie"
      ],
      "title": "Chart Type",
      "type": "string"
    },
    "group_by": {
      "enum": [
        "month",
        "career"
      ],
      "title": "Group By",
      "type": "string"
    },
    "indicator": {
      "enum": [
        "applications",
        "admitted",
        "new_enrollments",
        "dropouts",
        "graduates",
        "budget_mxn",
        "expenses_mxn",
        "total_enrollment",
        "scholarships",
        "capacity",
        "teachers"
      ],
      "title": "Indicator",
      "type": "string"
    },
    "month": {
      "anyOf": [
        {
          "maximum": 12,
          "minimum": 1,
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Month"
    },
    "year": {
      "maximum": 2025,
      "minimum": 2014,
      "title": "Year",
      "type": "integer"
    }
  },
  "required": [
    "indicator",
    "group_by",
    "chart_type",
    "year"
  ],
  "title": "generate_chartArguments",
  "type": "object"
}
```

</details>

#### Errores declarados

| Código | Descripción |
|---|---|
| `authentication_required` | Falta el JWT o es inválido o vencido. |
| `career_not_found` | El código o nombre oficial de la carrera no existe. |
| `data_invalid` | Los indicadores contienen datos malformados. |
| `invalid_chart_combination` | El agrupamiento no admite el tipo de gráfica o el filtro. |
| `mongo_query_failed` | Falló la consulta de indicadores. |
| `mongo_unavailable` | MongoDB no está disponible. |
| `permission_denied` | El perfil no existe o carece del rol requerido. |
| `profile_unavailable` | No se pudo comprobar el perfil. |

### `get_subscription_status`

Devuelve el plan del usuario autenticado y el estado de su suscripcion de pago
        (inactive si nunca ha contratado el plan premium).

| Autenticación | Perfil requerido | Rol requerido | Planes permitidos |
|---|---|---|---|
| `jwt` | Sí | Sin restricción | `free`, `premium` |

#### Parámetros de entrada

Sin parámetros declarados.

<details>
<summary>Esquema de entrada y restricciones</summary>

```json
{
  "properties": {},
  "title": "get_subscription_statusArguments",
  "type": "object"
}
```

</details>

#### Errores declarados

| Código | Descripción |
|---|---|
| `authentication_required` | Falta el JWT o es inválido o vencido. |
| `profile_unavailable` | No se pudo comprobar el perfil. |

### `get_user_profile`

Devuelve el perfil del usuario autenticado: correo, rol (user/admin) y plan (free/premium).

| Autenticación | Perfil requerido | Rol requerido | Planes permitidos |
|---|---|---|---|
| `jwt` | Sí | Sin restricción | `free`, `premium` |

#### Parámetros de entrada

Sin parámetros declarados.

<details>
<summary>Esquema de entrada y restricciones</summary>

```json
{
  "properties": {},
  "title": "get_user_profileArguments",
  "type": "object"
}
```

</details>

#### Errores declarados

| Código | Descripción |
|---|---|
| `authentication_required` | Falta el JWT o es inválido o vencido. |
| `profile_unavailable` | No se pudo comprobar el perfil. |

### `ping`

Herramienta de prueba: confirma que el servidor MCP responde.

| Autenticación | Perfil requerido | Rol requerido | Planes permitidos |
|---|---|---|---|
| `none` | No | Sin restricción | Sin restricción |

#### Parámetros de entrada

Sin parámetros declarados.

<details>
<summary>Esquema de entrada y restricciones</summary>

```json
{
  "properties": {},
  "title": "pingArguments",
  "type": "object"
}
```

</details>

#### Errores declarados

Sin códigos de error declarados.

### `query_admin_indicators`

Consulta indicadores sintéticos por año, mes y carrera. Requiere el rol admin.

        Usa career_name para el nombre que escribió el usuario y career_id para un código explícito de dos caracteres.
        Omite ambos filtros solo para una consulta general. Ante career_not_found o career_mismatch, pide aclaración.
        Omite el mes para obtener los flujos acumulados y el cierre de diciembre.
        El estado partial indica que faltan los pares de mes y carrera en missing.
        En una consulta anual, year_end es nulo si diciembre está incompleto.

| Autenticación | Perfil requerido | Rol requerido | Planes permitidos |
|---|---|---|---|
| `jwt` | Sí | `admin` | `free`, `premium` |

#### Parámetros de entrada

| Parámetro | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `career_id` | string \| null | No | — |
| `career_name` | string \| null | No | — |
| `month` | integer \| null | No | — |
| `year` | integer | Sí | — |

<details>
<summary>Esquema de entrada y restricciones</summary>

```json
{
  "additionalProperties": false,
  "properties": {
    "career_id": {
      "anyOf": [
        {
          "enum": [
            "01",
            "02",
            "03",
            "04",
            "05",
            "06",
            "07",
            "08",
            "09",
            "10"
          ],
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Career Id"
    },
    "career_name": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Career Name"
    },
    "month": {
      "anyOf": [
        {
          "maximum": 12,
          "minimum": 1,
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Month"
    },
    "year": {
      "maximum": 2025,
      "minimum": 2014,
      "title": "Year",
      "type": "integer"
    }
  },
  "required": [
    "year"
  ],
  "title": "query_admin_indicatorsArguments",
  "type": "object"
}
```

</details>

#### Errores declarados

| Código | Descripción |
|---|---|
| `authentication_required` | Falta el JWT o es inválido o vencido. |
| `career_mismatch` | El nombre y el código corresponden a carreras distintas. |
| `career_not_found` | El nombre indicado no coincide con una carrera oficial. |
| `mongo_query_failed` | No se pudieron consultar los indicadores. |
| `mongo_unavailable` | MongoDB no está disponible. |
| `permission_denied` | El perfil no existe o carece del rol requerido. |
| `profile_unavailable` | No se pudo comprobar el perfil. |

## mcp-estudiantes

### `generate_chart`

Genera una gráfica agregada de datos sintéticos (indicador × agrupación × tipo).

        Indicadores: student_count, average_grade, average_attendance, average_failed_subjects.
        Agrupación: career, semester, enrollment_year, academic_status.
        Tipo: bar, line, pie, scatter. Pie solo con conteos; line/scatter con eje numérico.
        Requiere JWT válido; disponible para plan gratuito y premium.

| Autenticación | Perfil requerido | Rol requerido | Planes permitidos |
|---|---|---|---|
| `jwt` | No | Sin restricción | Sin restricción |

#### Parámetros de entrada

| Parámetro | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `agrupacion` | string | Sí | — |
| `indicador` | string | Sí | — |
| `tipo` | string | Sí | — |

<details>
<summary>Esquema de entrada y restricciones</summary>

```json
{
  "additionalProperties": false,
  "properties": {
    "agrupacion": {
      "enum": [
        "career",
        "semester",
        "enrollment_year",
        "academic_status"
      ],
      "title": "Agrupacion",
      "type": "string"
    },
    "indicador": {
      "enum": [
        "student_count",
        "average_grade",
        "average_attendance",
        "average_failed_subjects"
      ],
      "title": "Indicador",
      "type": "string"
    },
    "tipo": {
      "enum": [
        "bar",
        "line",
        "pie",
        "scatter"
      ],
      "title": "Tipo",
      "type": "string"
    }
  },
  "required": [
    "indicador",
    "agrupacion",
    "tipo"
  ],
  "title": "generate_chartArguments",
  "type": "object"
}
```

</details>

#### Errores declarados

| Código | Descripción |
|---|---|
| `authentication_required` | Falta el JWT o es inválido o vencido. |
| `invalid_combination` | La combinación de indicador, agrupación y tipo de gráfica no es válida. |
| `mongo_query_failed` | No se pudo agregar el indicador por grupo para la gráfica. |
| `mongo_unavailable` | MongoDB no está disponible. |

### `get_subscription_status`

Devuelve el plan del usuario autenticado y el estado de su suscripcion de pago
        (inactive si nunca ha contratado el plan premium).

| Autenticación | Perfil requerido | Rol requerido | Planes permitidos |
|---|---|---|---|
| `jwt` | Sí | Sin restricción | `free`, `premium` |

#### Parámetros de entrada

Sin parámetros declarados.

<details>
<summary>Esquema de entrada y restricciones</summary>

```json
{
  "properties": {},
  "title": "get_subscription_statusArguments",
  "type": "object"
}
```

</details>

#### Errores declarados

| Código | Descripción |
|---|---|
| `authentication_required` | Falta el JWT o es inválido o vencido. |
| `profile_unavailable` | No se pudo comprobar el perfil. |

### `get_user_profile`

Devuelve el perfil del usuario autenticado: correo, rol (user/admin) y plan (free/premium).

| Autenticación | Perfil requerido | Rol requerido | Planes permitidos |
|---|---|---|---|
| `jwt` | Sí | Sin restricción | `free`, `premium` |

#### Parámetros de entrada

Sin parámetros declarados.

<details>
<summary>Esquema de entrada y restricciones</summary>

```json
{
  "properties": {},
  "title": "get_user_profileArguments",
  "type": "object"
}
```

</details>

#### Errores declarados

| Código | Descripción |
|---|---|
| `authentication_required` | Falta el JWT o es inválido o vencido. |
| `profile_unavailable` | No se pudo comprobar el perfil. |

### `ping`

Herramienta de prueba: confirma que el servidor MCP responde.

| Autenticación | Perfil requerido | Rol requerido | Planes permitidos |
|---|---|---|---|
| `none` | No | Sin restricción | Sin restricción |

#### Parámetros de entrada

Sin parámetros declarados.

<details>
<summary>Esquema de entrada y restricciones</summary>

```json
{
  "properties": {},
  "title": "pingArguments",
  "type": "object"
}
```

</details>

#### Errores declarados

Sin códigos de error declarados.

### `predict_risk`

Premium: puntaje ilustrativo de riesgo de deserción para un ID sintético activo.

        Requiere plan premium y JWT; no devuelve datos identificatorios ni equivale a un diagnóstico.

| Autenticación | Perfil requerido | Rol requerido | Planes permitidos |
|---|---|---|---|
| `jwt` | Sí | Sin restricción | `premium` |

#### Parámetros de entrada

| Parámetro | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `student_id` | integer | Sí | — |

<details>
<summary>Esquema de entrada y restricciones</summary>

```json
{
  "additionalProperties": false,
  "properties": {
    "student_id": {
      "maximum": 999999999,
      "minimum": 1,
      "title": "Student Id",
      "type": "integer"
    }
  },
  "required": [
    "student_id"
  ],
  "title": "predict_riskArguments",
  "type": "object"
}
```

</details>

#### Errores declarados

| Código | Descripción |
|---|---|
| `authentication_required` | Falta el JWT o es inválido o vencido. |
| `invalid_data` | Las variables académicas son incompletas o inválidas. |
| `model_unavailable` | El modelo correspondiente falta o es inválido. |
| `mongo_query_failed` | No se pudo consultar el registro académico del estudiante por ID. |
| `mongo_unavailable` | MongoDB no está disponible. |
| `premium_required` | Se requiere el plan Premium. |
| `profile_unavailable` | No se pudo comprobar el perfil. |

### `query_dataset_summary`

Resume una cohorte sintética por carrera y año de ingreso. Requiere un JWT válido.

        Usa career_name para el nombre que escribió el usuario y career_id para un código explícito de dos caracteres.
        Omite ambos filtros solo para una consulta general. Ante career_not_found o career_mismatch, pide aclaración.
        El promedio académico y el porcentaje de asistencia se expresan en escala de 0 a 100.
        Un grupo de menos de diez estudiantes devuelve suppressed sin estadísticas.

| Autenticación | Perfil requerido | Rol requerido | Planes permitidos |
|---|---|---|---|
| `jwt` | No | Sin restricción | Sin restricción |

#### Parámetros de entrada

| Parámetro | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `career_id` | string \| null | No | — |
| `career_name` | string \| null | No | — |
| `enrollment_year` | integer \| null | No | — |

<details>
<summary>Esquema de entrada y restricciones</summary>

```json
{
  "additionalProperties": false,
  "properties": {
    "career_id": {
      "anyOf": [
        {
          "enum": [
            "01",
            "02",
            "03",
            "04",
            "05",
            "06",
            "07",
            "08",
            "09",
            "10"
          ],
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Career Id"
    },
    "career_name": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Career Name"
    },
    "enrollment_year": {
      "anyOf": [
        {
          "maximum": 2025,
          "minimum": 2014,
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Enrollment Year"
    }
  },
  "title": "query_dataset_summaryArguments",
  "type": "object"
}
```

</details>

#### Errores declarados

| Código | Descripción |
|---|---|
| `authentication_required` | Falta el JWT o es inválido o vencido. |
| `career_mismatch` | El nombre y el código corresponden a carreras distintas. |
| `career_not_found` | El nombre indicado no coincide con una carrera oficial. |
| `mongo_query_failed` | No se pudo consultar el resumen. |
| `mongo_unavailable` | MongoDB no está disponible. |

### `run_clustering`

Premium: segmenta estudiantes sintéticos con K-Means; k entero de 2 a 8.

        Devuelve tamaños y promedios por grupo (mínimo 10), nunca filas individuales.
        Se recalcula con datos actuales de MongoDB y semilla 42, sin reentrenar en el chat.

| Autenticación | Perfil requerido | Rol requerido | Planes permitidos |
|---|---|---|---|
| `jwt` | Sí | Sin restricción | `premium` |

#### Parámetros de entrada

| Parámetro | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `k` | integer | Sí | — |

<details>
<summary>Esquema de entrada y restricciones</summary>

```json
{
  "additionalProperties": false,
  "properties": {
    "k": {
      "maximum": 8,
      "minimum": 2,
      "title": "K",
      "type": "integer"
    }
  },
  "required": [
    "k"
  ],
  "title": "run_clusteringArguments",
  "type": "object"
}
```

</details>

#### Errores declarados

| Código | Descripción |
|---|---|
| `authentication_required` | Falta el JWT o es inválido o vencido. |
| `data_limit_exceeded` | El análisis admite como máximo 5000 registros. |
| `invalid_data` | Las variables académicas son incompletas o inválidas. |
| `model_unavailable` | El modelo correspondiente falta o es inválido. |
| `mongo_query_failed` | No se pudieron consultar los registros académicos para el agrupamiento. |
| `mongo_unavailable` | MongoDB no está disponible. |
| `premium_required` | Se requiere el plan Premium. |
| `profile_unavailable` | No se pudo comprobar el perfil. |
