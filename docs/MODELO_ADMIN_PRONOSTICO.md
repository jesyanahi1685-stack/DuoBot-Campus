# Ficha técnica del pronóstico de demanda administrativa

## Objetivo y datos

Estimar el número mensual de solicitudes de admisión (`applications`) por carrera para un horizonte de uno a doce meses. La variable mide el interés simulado antes de las admisiones y las inscripciones. El panel contiene 1,440 observaciones de diez carreras, de enero de 2014 a diciembre de 2025. El lector verifica cobertura mensual, identificadores, tipos y concordancia con el catálogo.

Febrero y agosto concentran las 240 observaciones de los meses de ingreso. El calendario del generador fija cero solicitudes en las otras 1,200 observaciones. Los datos son sintéticos y el modelo es una **demostración académica**. Sus valores no estiman demanda real.

## Entrenamiento y evaluación

- Ridge usa indicadores de carrera, mes activo e interacción carrera–mes, más las solicitudes observadas del mismo mes del año anterior. La matriz tiene 33 columnas y el modelo añade un intercepto. En los demás meses devuelve cero por el calendario sintético.
- Se utilizó el solver SVD determinista con un hilo. La fase fija la semilla 43 para procesos aleatorios. La estimación de Ridge elegida carece de pasos aleatorios.
- La validación pronosticó doce meses desde diciembre de 2022 y diciembre de 2023. Cada ajuste solo recibió observaciones hasta su origen. El rezago máximo de cada ejercicio corresponde a un periodo observado. Se excluyeron las admisiones, inscripciones y demás variables del mes objetivo.
- La regularización se seleccionó con el menor MAE medio de febrero y agosto. En caso de empate, se prefiere el alfa mayor.

| Alfa | MAE activo 2023 | MAE activo 2024 | MAE activo medio |
|---:|---:|---:|---:|
| 1 | 13.25 | 9.95 | 11.600 |
| 10 | 12.45 | 9.85 | 11.150 |
| **100** | **11.35** | **9.80** | **10.575** |

Se reservó 2025 para evaluación final, con origen en diciembre de 2024. Las predicciones se redondearon al entero más cercano, con empate al par, y se acotaron a cero como mínimo. El promedio histórico por carrera y mes se calculó con 2014–2024. La referencia estacional usa el mes correspondiente de 2024. El horizonte de doce meses cubre un ciclo completo con rezagos observados.

## Resultados de 2025

| Método | MAE global, 120 observaciones | RMSE global | MAE activo, 20 observaciones | RMSE activo |
|---|---:|---:|---:|---:|
| **Ridge, alfa 100** | **1.550** | **4.577** | **9.300** | **11.212** |
| Promedio histórico | 1.575 | 4.812 | 9.450 | 11.788 |
| Mismo mes del año anterior | 2.158 | 6.450 | 12.950 | 15.800 |

| Carrera | MAE global | RMSE global | MAE activo | RMSE activo |
|---|---:|---:|---:|---:|
| 01 | 0.833 | 2.198 | 5.000 | 5.385 |
| 02 | 1.500 | 4.203 | 9.000 | 10.296 |
| 03 | 1.000 | 2.944 | 6.000 | 7.211 |
| 04 | 2.667 | 6.646 | 16.000 | 16.279 |
| 05 | 2.417 | 6.487 | 14.500 | 15.890 |
| 06 | 1.500 | 4.203 | 9.000 | 10.296 |
| 07 | 1.917 | 5.393 | 11.500 | 13.210 |
| 08 | 0.583 | 1.756 | 3.500 | 4.301 |
| 09 | 1.917 | 5.605 | 11.500 | 13.730 |
| 10 | 1.167 | 3.291 | 7.000 | 8.062 |

Ridge redujo el MAE activo en 0.15 solicitudes frente al promedio histórico y en 3.65 frente al rezago estacional. La ventaja sobre el promedio histórico es pequeña y varía por carrera. Cada carrera aporta solo dos observaciones activas al conjunto final. Los ceros del calendario reducen las métricas globales, por lo que el MAE y el RMSE de febrero y agosto describen mejor el error en meses con demanda. Las métricas de los tres métodos por carrera están en [forecast_metrics.json](../services/mcp-admin/models_ml/forecast_metrics.json).

## Artefacto y verificación

Después de evaluar y comparar los métodos, se reajustó Ridge con los datos disponibles hasta diciembre de 2025. La evaluación anterior pertenece al modelo con corte en diciembre de 2024. El artefacto inicia su horizonte en enero de 2026, después del último periodo del dataset, con independencia de la fecha de consulta.

[forecast.json](../services/mcp-admin/models_ml/forecast.json) tiene 2,632 bytes. Incluye coeficientes, intercepto, orden de variables, versiones, corte y huellas de la ventana de doce meses por carrera. [forecast_metrics.json](../services/mcp-admin/models_ml/forecast_metrics.json) tiene 11,339 bytes y registra los cortes, las métricas, la huella SHA-256 del modelo y las huellas del panel.

Dos entrenamientos en procesos independientes generaron ambos archivos byte por byte. Las 120 predicciones de evaluación y las 120 entradas del artefacto reajustado dieron los mismos conteos que scikit-learn. La diferencia numérica máxima fue `7.11e-15` en ambos grupos, con tolerancia absoluta `1e-10`. Las comprobaciones rechazaron parámetros con dimensiones inválidas, valores no finitos y un JSON alterado. La mediana de inferencia local por observación fue de 0.74–0.77 µs entre ambas corridas, con el JSON ya cargado.

## Reproducción

La imagen local `duobot-avance3-validacion:py312-bce9e91-u522jonv` se verificó con ID `sha256:592a1a55745dde96b648a681d76540a9fd0cff4fc2453acc72c15ca39a85bf32`. Usa Python 3.12.16 y las versiones científicas de [requirements-lock.txt](../ml/requirements-lock.txt). La huella SHA-256 del CSV es `deb2a2eeff68c48c179d5d5a6f1bf60120bec4d0fbddaa9db3df510198b5db26`. La huella del panel normalizado es `48bd7bea9056f3cf05c446534d31a6cbc22d8313c552a245ff179b1f65a0f59c`.

Desde la raíz, prepara un directorio temporal de entradas con los tres módulos administrativos en `ml/`, el catálogo en `data/seed/shared/carreras.json` y una copia del CSV en `data/raw/administrativo.csv`. Crea un segundo directorio temporal para resultados. En PowerShell, asigna sus rutas absolutas a `$avance3Inputs` y `$avance3Results`.

```powershell
$avance3Image = 'duobot-avance3-validacion:py312-bce9e91-u522jonv'
docker image inspect --format '{{.Id}}' $avance3Image
docker run --rm --pull never --network none --read-only --tmpfs /tmp `
    --mount "type=bind,source=$avance3Inputs,target=/training,readonly" `
    --mount "type=bind,source=$avance3Results,target=/results" `
    --workdir /training `
    --env OPENBLAS_NUM_THREADS=1 --env OMP_NUM_THREADS=1 --env MKL_NUM_THREADS=1 `
    $avance3Image python -B ml/train_forecast.py `
    --csv data/raw/administrativo.csv --catalog data/seed/shared/carreras.json `
    --output-dir /results
Get-FileHash -Algorithm SHA256 (Join-Path $avance3Results 'forecast.json'), (Join-Path $avance3Results 'forecast_metrics.json')
```

Para repetir la prueba de reproducibilidad, ejecuta el contenedor de nuevo con otro directorio de salida vacío y compara las dos huellas. El entrenamiento escribe en ese directorio y deja el CSV original fuera del contenedor.
