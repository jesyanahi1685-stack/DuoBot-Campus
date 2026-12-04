# Ficha técnica del detector de anomalías administrativas

## Objetivo y datos

Identificar excesos financieros mensuales atípicos por carrera. El predictor es la razón `expenses_mxn / budget_mxn`. Esta razón reduce las diferencias de escala presupuestaria entre carreras. Se resta la mediana del mismo mes calendario estimada con el conjunto de entrenamiento. Los datos son sintéticos y los resultados pertenecen a una **demostración académica**.

El lector valida los importes antes de entrenar. Los presupuestos de valor cero dejan la razón sin definir y la fila se excluye de la puntuación y de la comparación. Los importes ausentes, negativos o no finitos invalidan el archivo. El panel original tiene 1,440 filas y todos sus presupuestos son positivos.

## Entrenamiento y calibración

| Conjunto | Periodo | Filas | Uso |
|---|---|---:|---|
| Entrenamiento | 2014–2017 | 480 | Medianas mensuales, dispersión y ajuste del bosque |
| Calibración | 2018 | 120 | Umbrales fijos |
| Evaluación | 2019–2025 | 840 | Comparación independiente y casos sembrados |

Isolation Forest ajustó 100 árboles con semilla 43, un hilo y hasta 256 observaciones por árbol. Se usó `-score_samples` para que un valor mayor represente una observación más atípica. El umbral es el percentil 99 con interpolación lineal entre las 63 observaciones de calibración con residuo positivo. Una alerta exige residuo positivo y puntuación estrictamente superior al umbral. El bosque y el umbral se congelaron antes de evaluar. Las fechas, carreras e identificadores de los dos casos sembrados solo se utilizaron para identificar sus resultados al evaluar.

El primer comparador usa `0.67448975 × residuo / MAD`, con la desviación absoluta mediana del mes estimada en entrenamiento. Si el MAD mensual vale cero, utiliza el MAD global y conserva el centro mensual. Si los dos valen cero, la referencia deja ese mes sin puntuación. Su umbral es el mayor entre 3.5 y el percentil 99 de calibración. El segundo comparador marca una razón estrictamente mayor que 1, equivalente a gasto superior al presupuesto.

## Evaluación independiente

| Método | Umbral | Casos sembrados detectados | Alertas totales | Alertas adicionales sin etiqueta |
|---|---:|---:|---:|---:|
| **Isolation Forest** | **0.676887454969** | **2 de 2** | **12** | **10** |
| Mediana y MAD | 3.5 | 2 de 2 | 2 | 0 |
| Gasto superior al presupuesto | 1.0 | 2 de 2 | 2 | 0 |

| Registro | Carrera y periodo | Gasto / presupuesto | Puntaje Isolation Forest | Posición | Detectado |
|---:|---|---:|---:|---:|---|
| 693 | 03, octubre de 2019 | 1.45 | 0.723518244740 | 1, empate de dos | Sí |
| 1222 | 02, marzo de 2024 | 1.45 | 0.723518244740 | 1, empate de dos | Sí |

Las posiciones de Isolation Forest se calculan entre las 443 observaciones con residuo positivo. Para mediana y MAD, los puntajes de los registros 693 y 1222 fueron 7.452846 y 7.083042, con posiciones 1 y 2. La regla de gasto dio 1.45 a ambos, empatados en primer lugar. [anomalies_metrics.json](../services/mcp-admin/models_ml/anomalies_metrics.json) contiene además las alertas y tasas por año.

Isolation Forest cumplió el criterio de recuperación de ambos casos y genera un puntaje para priorizar excesos relativos a su mes. Las dos referencias emitieron menos alertas en este panel. La regla presupuestaria obtuvo el mismo resultado que el detector robusto con una sola comparación. Las diez alertas adicionales de Isolation Forest quedan sin etiqueta y requieren revisión. La evaluación permite medir los casos sembrados y el volumen de alertas, con etiquetas insuficientes para estimar precisión o falsos positivos generales. Un gasto extraordinario legítimo o un desfase de registro contable puede dar lugar a una alerta.

## Artefacto y verificación

[anomalies.json](../services/mcp-admin/models_ml/anomalies.json) tiene 361,033 bytes e incluye las medianas, el umbral, la normalización de trayectorias y 18,566 nodos de 100 árboles. Cada nodo interno contiene índices de sus hijos y el umbral de división. Cada hoja contiene su corrección por tamaño. La inferencia convierte la variable a `float32` al recorrer el árbol y combina las profundidades con la misma normalización que scikit-learn. El archivo de métricas tiene 6,213 bytes e incluye la semilla, las versiones, las huellas SHA-256 y los cortes.

Dos procesos de entrenamiento independientes generaron ambos archivos byte por byte. El error observado frente a scikit-learn fue cero con tolerancia absoluta de `1e-12`. Las decisiones coincidieron en las 840 filas de evaluación y 27,684 entradas alrededor de divisiones de los árboles. Los puntajes observables más próximos a cada lado del umbral fueron 0.676843796952 y 0.677301895157. También se verificaron decisiones inmediatamente por debajo, en el umbral y por encima, además de la exclusión del residuo no positivo. La validación rechazó estructuras inconsistentes, valores no finitos y un artefacto alterado.

La mediana de inferencia local fue de 78.32–78.87 µs por fila entre las dos corridas, con el JSON ya cargado. La medición caracteriza el cálculo del puntaje y la decisión en el contenedor de entrenamiento. La latencia del servicio y su consumo total de memoria se medirán en la Fase 3.

## Reproducción

Usa Python 3.12.16, la imagen y los directorios temporales descritos en [la ficha de pronóstico](MODELO_ADMIN_PRONOSTICO.md#reproducción). Ejecuta el entrenador con el mismo panel, catálogo y versiones. Los resultados se escriben en el directorio temporal indicado.

```powershell
$avance3Image = 'duobot-avance3-validacion:py312-bce9e91-u522jonv'
docker image inspect --format '{{.Id}}' $avance3Image
docker run --rm --pull never --network none --read-only --tmpfs /tmp `
    --mount "type=bind,source=$avance3Inputs,target=/training,readonly" `
    --mount "type=bind,source=$avance3Results,target=/results" `
    --workdir /training `
    --env OPENBLAS_NUM_THREADS=1 --env OMP_NUM_THREADS=1 --env MKL_NUM_THREADS=1 `
    $avance3Image python -B ml/train_anomalies.py `
    --csv data/raw/administrativo.csv --catalog data/seed/shared/carreras.json `
    --output-dir /results
Get-FileHash -Algorithm SHA256 (Join-Path $avance3Results 'anomalies.json'), (Join-Path $avance3Results 'anomalies_metrics.json')
```

Repite la ejecución con otro directorio de salida vacío y compara ambas huellas con las registradas en la primera ejecución.
