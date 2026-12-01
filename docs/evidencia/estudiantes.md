<div align="center">

<img src="img/logo.png" alt="Logo DuoBot Campus" width="96" />

# DuoBot Estudiantes
### Informe de evidencias · Avance 2

<sub>Programación Lógica y Funcional · Unidad 4 · Pruebas del 30 de noviembre de 2026</sub>

</div>

---

| | |
| :--- | :--- |
| **Proyecto** | DuoBot Estudiantes: chatbot para analizar el desempeño de los estudiantes con consultas, gráficas y modelos de machine learning. |
| **Integrantes** | Jessika Diaz (23480898) · Yudel Gonzales (23481438) |
| **Repositorio** | <https://github.com/jesyanahi1685-stack/DuoBot-Campus> |
| **Demo** | <https://estudiantes-theta.vercel.app> |
| **Estado del backend** | <https://duobot-estudiantes.onrender.com/health> |

## 1. Resumen

DuoBot Estudiantes es una aplicación web cuyo chatbot es la interfaz principal. El 30 de noviembre de 2026 se probó su despliegue de prueba, con el frontend en Vercel, el backend en Render, PostgreSQL en Neon y MongoDB en Atlas. Este informe reúne la evidencia de los requisitos del Avance 2: autenticación, dos bases de datos conectadas, tres herramientas MCP funcionando, el primer flujo del chatbot y un pago integrado en modo de prueba con Stripe.

> [!NOTE]
> **Todo es de prueba.** Los datasets son sintéticos, las cuentas y correos son de prueba y Stripe opera en modo de prueba: no se usó ninguna tarjeta real.

## 2. Cumplimiento del Avance 2

| Requisito | Estado | Evidencia |
| :--- | :--- | :--- |
| Aplicación parcialmente funcional con autenticación | Cumplido | Figuras 1 a 3 y prueba de humo (`GET /me`) |
| Al menos dos bases de datos conectadas | Cumplido | PostgreSQL en Neon (perfil, rol y plan; `/me` en la prueba de humo) y MongoDB en Atlas (datos analíticos; Figura 4) |
| Al menos tres herramientas MCP funcionando | Cumplido | `get_user_profile`, `get_subscription_status` y `query_dataset_summary` (prueba de humo y Figura 4) |
| Primer flujo del chatbot | Cumplido | Figura 4 |
| Pago integrado en modo de prueba | Cumplido | Figuras 5 a 11 |
| README inicial | Cumplido | `README.md` del repositorio |
| Código y evidencia reproducible en el repositorio | Cumplido | Esta carpeta, `scripts/smoke_test.py` y `docs/DESPLIEGUE.md` |
| Instrucciones y enlaces para la revisión | Cumplido | Sección «Cómo revisar» del README |

**Herramientas MCP del proyecto:** `get_user_profile`, `get_subscription_status` y `query_dataset_summary`, además de `ping`. La prueba de humo confirma que las cuatro se anuncian y que las tres funcionales responden con la identidad del usuario autenticado.

## 3. Evidencias

### 3.1 Servicio y acceso

**Figura 1. Salud del backend de Estudiantes**

<img src="img/est-00-health-recorte.png" alt="Salud del backend de Estudiantes" width="760" />

La ruta `/health` del backend desplegado en Render responde `{"status":"ok","service":"mcp-estudiantes"}`. Demuestra que el servicio está desplegado y accesible. (Captura recortada.)

**Figura 2. Inicio de sesión**

<img src="img/est-01-login.png" alt="Inicio de sesión" width="760" />

Formulario de acceso de DuoBot Estudiantes, publicado en Vercel, con autenticación de Supabase. Demuestra la autenticación de usuarios.

**Figura 3. Interfaz del chat**

<img src="img/est-02-dashboard.png" alt="Interfaz del chat" width="760" />

Pantalla principal tras iniciar sesión: consultas sugeridas, cuenta y rol en el menú lateral, plan actual y acceso a la suscripción. Demuestra que el chatbot es la interfaz principal.

### 3.2 Chatbot y herramientas MCP

**Figura 4. Consulta de datos desde el chat**

<img src="img/est-02-chat-dataset.png" alt="Consulta de datos desde el chat" width="760" />

Con la pregunta «¿Cuántos estudiantes hay por carrera? usa el dataset y muestra una tabla breve», DuoBot invoca la herramienta `query_dataset_summary` y responde que hay 5.000 estudiantes, con una tabla por carrera de cantidad, promedio académico y asistencia. Demuestra el flujo chatbot, MCP y MongoDB Atlas.

### 3.3 Pagos en modo de prueba

**Figura 5. Pago rechazado**

<img src="img/est-03-pago-rechazado.png" alt="Pago rechazado" width="760" />

Checkout de Stripe en entorno de prueba (DuoBot Estudiantes Premium, MXN 99.00 al mes). Con la tarjeta de prueba `4000 0000 0000 0002`, Stripe rechaza el pago y el plan no cambia.

**Figura 6. Pago exitoso**

<img src="img/est-04-pago-ok.png" alt="Pago exitoso" width="760" />

El mismo formulario con la tarjeta de prueba `4242 4242 4242 4242`, que Stripe acepta.

**Figura 7. Plan Premium activo**

<img src="img/est-05-suscripcionactiva.png" alt="Plan Premium activo" width="760" />

Después del pago, la aplicación muestra «Plan actual: Premium», el botón «Administrar suscripción» y el aviso «Tu plan Premium está activo». El plan cambia por el webhook firmado de Stripe, no al volver de la página de pago.

### 3.4 Webhooks de Stripe y aislamiento entre proyectos

Una sola cuenta de Stripe sirve a los dos proyectos, de modo que cada endpoint recibe los eventos de ambos. Cada backend aplica solo los eventos marcados con su propio proyecto (`metadata.project`) y responde `ignored` a los demás. Las capturas siguientes y las del informe de Administrativo muestran los mismos eventos con respuestas distintas en cada endpoint.

**Figura 8. Entregas del webhook de Estudiantes**

<img src="img/stripe-entregasdeeventos-estudiantes.png" alt="Entregas del webhook de Estudiantes" width="760" />

Los eventos `checkout.session.completed` y `customer.subscription.created` se entregaron al endpoint de Estudiantes con respuesta HTTP 200.

**Figura 9. Evento del propio proyecto**

<img src="img/stripe-active-estudiantes.png" alt="Evento del propio proyecto" width="760" />

Para el pago de Estudiantes, el backend responde `{"received": true, "result": "updated:active"}`: aplicó la suscripción y activó el plan.

**Figura 10. Evento de otro proyecto**

<img src="img/stripe-ignored-estudiantes.png" alt="Evento de otro proyecto" width="760" />

El pago de Administrativo también llegó a este endpoint; Estudiantes responde `{"received": true, "result": "ignored"}` y no modifica ninguna cuenta.

**Figura 11. Panel de Stripe en entorno de prueba**

<img src="img/stripe-dashboard.png" alt="Panel de Stripe en entorno de prueba" width="760" />

El panel muestra el aviso «Estás haciendo pruebas en un entorno de prueba», por lo que ningún pago fue real. El volumen bruto del día es MXN 198.00, que coincide con las dos suscripciones de prueba de MXN 99.00 que aparecen en los webhooks.

## 4. Prueba de humo contra el despliegue

Reporte generado por `scripts/smoke_test.py` contra el backend desplegado de Estudiantes, con el token de una cuenta de prueba (archivo completo: `smoke_20261130_estudiantes_render.txt`).

| Estado | Comprobación | Resultado |
| :--- | :--- | :--- |
| OK | GET /health | mcp-estudiantes |
| OK | GET /me | rol=user, plan=free |
| OK | MCP list_tools | 4 herramientas anunciadas |
| OK | MCP get_user_profile | identidad, rol y plan coinciden con /me |
| OK | MCP get_subscription_status | la herramienta devolvió plan y estado de suscripción |
| OK | MCP query_dataset_summary | consulta al dataset sintético correcta |
| OK | POST /chat | el asistente devolvió texto |
| OK | POST /billing/portal | HTTP 404 sin cliente Stripe |
| OK | Resultado | comprobaciones requeridas correctas |

## 5. Pruebas automáticas e integración continua

- Ejecución local sobre `main`: 59 pruebas aprobadas y 1 omitida (requiere MongoDB local).
- GitHub Actions ejecuta en cada Pull Request las pruebas de los dos backends, la compilación de los dos frontends y una comprobación de que el código común de ambos servicios no diverge. Las cinco comprobaciones son obligatorias para unir a `main`.

## 6. Limitaciones y pendientes

- **Premium todavía no desbloquea funciones.** El plan se contrata y se refleja en la cuenta, pero ninguna herramienta decide según el plan. Las herramientas exclusivas de Premium (clustering y predicción de riesgo) se incorporan en el Avance 3.
- **Portal de suscripción:** no se incluye una captura útil del portal de gestión de Stripe; queda pendiente.
- **Servicios gratuitos:** Render duerme los backends tras 15 minutos sin uso (la primera respuesta tarda cerca de un minuto), y Neon y Atlas tienen límites de almacenamiento.
- **Seguridad del demo:** MongoDB Atlas permite acceso desde cualquier IP porque Render gratuito no tiene IP fija, y la confirmación de correo de Supabase está desactivada. Ambas decisiones se documentan en el README.
- **Un solo proyecto de Supabase** para las dos aplicaciones (decisión documentada en el README, con la alternativa para un proyecto real).
- **Datos y cuentas de prueba:** los datasets son sintéticos y las cuentas, correos y tarjetas son de prueba.

## 7. Cómo reproducir

1. Abre <https://duobot-estudiantes.onrender.com/health> y espera `{"status":"ok"}`. Si el servicio estaba dormido, puede tardar cerca de un minuto.
2. Abre <https://estudiantes-theta.vercel.app>, regístrate (la confirmación por correo está desactivada) o inicia sesión con las cuentas de prueba enviadas por correo.
3. Pregunta en el chat, por ejemplo: «¿Cuántos estudiantes hay por carrera? usa el dataset y muestra una tabla breve.»
4. Abre «Mejorar a Premium» con una cuenta de plan gratuito. Prueba primero la tarjeta `4000 0000 0000 0002` (rechazada) y luego `4242 4242 4242 4242`, con una fecha futura, cualquier CVC y datos inventados.
5. Para repetir la prueba de humo, sigue la sección 11 de [`docs/README_TECNICO.md`](../README_TECNICO.md) y la sección 7 de [`docs/DESPLIEGUE.md`](../DESPLIEGUE.md).

> [!NOTE]
> **Sobre las capturas:** los correos que se ven pertenecen a cuentas de prueba. Las capturas de salud del servicio y la de rol de administrador están recortadas a la zona relevante; los originales se conservan en [`img/`](img/).

---

<div align="center"><sub><a href="README.md">← Índice de evidencia</a></sub></div>
