# Avance 3 — Aporte 3: interfaz, historial y demostración

## Alcance

Se conserva ChartView (SVG, cuatro tipos) y chart-spec.ts, implementados en PR #39. Ambas copias ya son idénticas y tienen ejemplos JSON en `scripts/fixtures/chart-specs.json`. No se añade una biblioteca gráfica. Se mejora la experiencia del chat y se recuperan gráficas guardadas mediante el historial existente (PR #27/#29).

- Ambas aplicaciones listan las últimas conversaciones del usuario por `GET /conversations` y recuperan texto y gráficas por `GET /conversations/{id}` con el JWT de la sesión. No se guarda historial privado en localStorage. Nueva conversación separa el contexto y no borra conversaciones. El backend conserva la autorización y el aislamiento. Se evita cambiar de conversación durante una solicitud pendiente; una selección fallida conserva la conversación anterior. En Estudiantes se reutiliza el menú lateral; en Administrativo se añade panel plegable móvil.
- El contador usa los valores reales de `/chat`. En `429 quota_exceeded` se muestra el saldo cero y el reinicio a medianoche de Monterrey. Cuando el saldo no es conocido se indica que se actualizará con una consulta; no se inventa una cuota. El botón de mejora lleva al control Stripe existente, no activa Premium por sí solo.
- Extensión compatible de `/chat`: `premium_required` es un booleano que se deriva de una denegación de herramienta MCP (`isError` y código `premium_required` al inicio del error, incluyendo el prefijo de FastMCP). No se interpreta el texto de Claude como autorización. El backend sigue decidiendo roles y planes; Premium no concede rol admin. El aviso se muestra en la respuesta actual, no se almacena en el historial antiguo (no se añadió migración). Coordinar con Jessika la extensión antes de integrar y desplegar ambos servicios.
- No modifica entrenadores, artefactos de modelos, credenciales, configuración de despliegue, tablas, migraciones, guardas de seguridad ni cobros.

## Verificaciones

Desde la raíz, con Node 22:

```powershell
node --experimental-strip-types --test scripts/test_chart_spec.mjs scripts/test_chat_continuity.mjs scripts/test_aporte3_ui.mjs
python scripts/check_common.py
git diff --check
```

Resultado de la preparación: 28 pruebas Node aprobadas (9 gráficas, 10 continuidad, 9 historial/estado); código común coincidente; TypeScript de Administrativo sin diagnósticos utilizando dependencias del ZIP anterior; prueba de componentes de Administrativo en Chromium con API simulada: historial, gráfica, tabla, Premium, 429, nueva conversación y móvil a 390 px, sin errores JavaScript. No son pruebas contra Render.

Se añadieron `test_premium_notice.py` en ambos servicios y se ajustó la expectativa exacta de `test_chat_foundation.py` al nuevo campo. Ejecutar en cada backend con sus dependencias instaladas:

```powershell
python -m pytest tests/test_premium_notice.py tests/test_chat_foundation.py tests/test_conversations.py
```

Pendiente: suites Python (MCP y Anthropic no instalados en el entorno de preparación), `npm run build` en las dos apps y TypeScript completo de Estudiantes (registro npm inaccesible), verificación del menú en Estudiantes y del contrato real desplegado. No declarar estas pruebas aprobadas hasta obtener resultados reales. Las capturas y el video de respaldo de preparación son simulaciones de componentes, no evidencias de un despliegue.

## Matriz para revisión final

| Prueba | Resultado esperado |
| --- | --- |
| Usuario autorizado, consulta gráfica | Gráfica real y tabla «Ver datos», cuota que devuelve el servidor |
| Nueva conversación y selección de previa | Nuevo ID al enviar; recupera texto y gráficas anteriores; siguiente consulta conserva el ID correcto |
| Otra cuenta | El servidor no lista conversaciones ajenas ni devuelve sus detalles |
| Usuario gratuito en herramienta Premium | Aviso y acceso al control de suscripción, sin conceder permiso |
| Rol user en herramienta admin | Rechazo de permiso; no se confunde con plan Premium |
| HTTP 429 controlado | Aviso de cuota agotada y saldo cero; borrador recuperado |
| 401 / red / 404 | Sesión vencida, aviso de red o conversación no encontrada; no se pierde la conversación anterior al fallar su apertura |
| Escritorio y móvil en ambas apps | Panel navegable por teclado, gráficas y chat sin desbordamiento general |

No agotar la cuota remota deliberadamente ni realizar pagos reales. Probar 429 mediante simulación local. Para el video definitivo, usar cuentas autorizadas y grabar el flujo real después de que CI y el despliegue actualizado estén disponibles.
