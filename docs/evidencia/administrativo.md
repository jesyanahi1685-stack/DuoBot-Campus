<div align="center">

<img src="img/logo.png" alt="Logo DuoBot Campus" width="96" />

# DuoBot Administrativo
### Informe de evidencias · Avance 2

<sub>Programación Lógica y Funcional · Unidad 4 · Pruebas del 30 de noviembre de 2026</sub>

</div>

---

| | |
| :--- | :--- |
| **Proyecto** | DuoBot Administrativo: chatbot para consultar indicadores administrativos del campus, con gráficas y modelos de machine learning. |
| **Integrantes** | Miranda Alvarez (23480831) · Diego Mireles (23481455) |
| **Repositorio** | <https://github.com/jesyanahi1685-stack/DuoBot-Campus> |
| **Demo** | <https://admin-beta-tan-43.vercel.app> |
| **Estado del backend** | <https://duobot-admin.onrender.com/health> |

## 1. Resumen

DuoBot Administrativo es una aplicación web cuyo chatbot es la interfaz principal. El 30 de noviembre de 2026 se probó su despliegue de prueba, con el frontend en Vercel, el backend en Render, PostgreSQL en Neon y MongoDB en Atlas. Este informe reúne la evidencia de los requisitos del Avance 2: autenticación, dos bases de datos conectadas, tres herramientas MCP funcionando, el primer flujo del chatbot y un pago integrado en modo de prueba con Stripe.

> [!NOTE]
> **Todo es de prueba.** Los datasets son sintéticos, las cuentas y correos son de prueba y Stripe opera en modo de prueba: no se usó ninguna tarjeta real.

## 2. Cumplimiento del Avance 2

| Requisito | Estado | Evidencia |
| :--- | :--- | :--- |
| Aplicación parcialmente funcional con autenticación | Cumplido | Figuras 1 a 3 y prueba de humo (`GET /me`) |
| Al menos dos bases de datos conectadas | Cumplido | PostgreSQL en Neon (perfil, rol y plan; `/me` en la prueba de humo) y MongoDB en Atlas (indicadores; Figuras 4 y 5) |
| Al menos tres herramientas MCP funcionando | Cumplido | `get_user_profile`, `get_subscription_status` y `query_admin_indicators` (prueba de humo y Figuras 4 y 5) |
| Primer flujo del chatbot | Cumplido | Figuras 4, 5 y 7 |
| Roles y autorización en el servidor | Verificado | Rol `admin` (Figura 3) frente a rol `user` rechazado (Figuras 6 y 7) |
| Pago integrado en modo de prueba | Cumplido | Figuras 8 a 14 |
| README inicial | Cumplido | `README.md` del repositorio |
| Código y evidencia reproducible en el repositorio | Cumplido | Esta carpeta, `scripts/smoke_test.py` y `docs/DESPLIEGUE.md` |
| Instrucciones y enlaces para la revisión | Cumplido | Sección «Cómo revisar» del README |

**Herramientas MCP del proyecto:** `get_user_profile`, `get_subscription_status` y `query_admin_indicators` (esta última exige rol `admin`), además de `ping`. La prueba de humo confirma que las cuatro se anuncian y que las tres funcionales responden con la identidad del usuario autenticado.

## 3. Evidencias

### 3.1 Servicio y acceso

**Figura 1. Salud del backend de Administrativo**

<img src="img/adm-00-health-recorte.png" alt="Salud del backend de Administrativo" width="760" />

La ruta `/health` del backend desplegado en Render responde `{"status":"ok","service":"mcp-admin"}`. Demuestra que el servicio está desplegado y accesible. (Captura recortada.)

**Figura 2. Inicio de sesión**

<img src="img/adm-01-login.png" alt="Inicio de sesión" width="760" />

Portal de gestión de DuoBot Administrativo, publicado en Vercel, con autenticación de Supabase.

**Figura 3. Cuenta con rol de administrador**

<img src="img/adm-02-rol-admin-recorte.png" alt="Cuenta con rol de administrador" width="760" />

El encabezado muestra la cuenta de prueba con «Rol: admin». Las consultas de indicadores aparecen marcadas con «Requiere rol admin». (Captura recortada a la parte superior.)

### 3.2 Chatbot y herramientas MCP

**Figura 4. Consulta de indicadores**

<img src="img/adm-03-indicadores.png" alt="Consulta de indicadores" width="760" />

Con la pregunta «Dame los indicadores de matrícula del año 2024, con énfasis en marzo para la carrera 02», DuoBot invoca `query_admin_indicators` y empieza su respuesta con la matrícula total de 178 estudiantes (capacidad: 350).

**Figura 5. Respuesta completa**

<img src="img/adm-03-indicadores-completo.png" alt="Respuesta completa" width="760" />

La respuesta completa a la misma pregunta: matrícula total de 178 estudiantes (50.9 % de la capacidad de 350), 98 becas, presupuesto de MXN 231,300, gastos de MXN 335,385 (superan el presupuesto en MXN 104,085) y 8 docentes. Captura publicada previamente en el repositorio, con la interfaz en tema claro y el correo ocultado.

**Figura 6. Cuenta de rol usuario con plan gratuito**

<img src="img/adm-04-plan-gratuito.png" alt="Cuenta de rol usuario con plan gratuito" width="760" />

Una cuenta con «Rol: user» y plan Gratuito. El panel inferior aclara que «El plan no modifica los permisos de tu rol».

**Figura 7. Consulta rechazada por permisos**

<img src="img/adm-08-permisos-user.png" alt="Consulta rechazada por permisos" width="760" />

La cuenta de rol `user` pide los indicadores de matrícula de 2024 y el asistente responde que no puede mostrarlos porque la consulta requiere el rol de administrador. La cuenta ya tenía plan Premium, por lo que pagar no otorga permisos de administrador. Demuestra la autorización en el servidor.

### 3.3 Pagos en modo de prueba

**Figura 8. Pago rechazado**

<img src="img/adm-05-pago-rechazado.png" alt="Pago rechazado" width="760" />

Checkout de Stripe en entorno de prueba (DuoBot Administrativo Premium, MXN 99.00 al mes). Con la tarjeta `4000 0000 0000 0002`, Stripe rechaza el pago y el plan no cambia.

**Figura 9. Pago exitoso**

<img src="img/adm-06-pago-ok.png" alt="Pago exitoso" width="760" />

El mismo formulario con la tarjeta de prueba `4242 4242 4242 4242`.

**Figura 10. Plan Premium activo**

<img src="img/adm-06-suscripcionactiva.png" alt="Plan Premium activo" width="760" />

Después del pago, la aplicación muestra el plan Premium y el botón «Administrar suscripción». La cuenta conserva «Rol: user»: el plan y el rol son independientes.

### 3.4 Webhooks de Stripe y aislamiento entre proyectos

Una sola cuenta de Stripe sirve a los dos proyectos, de modo que cada endpoint recibe los eventos de ambos. Cada backend aplica solo los eventos marcados con su propio proyecto (`metadata.project`) y responde `ignored` a los demás. Los eventos de las 02:29:45 y 02:29:46 UTC (hora universal) corresponden al pago de Administrativo: aquí se aplican (`updated:active`) y en el endpoint de Estudiantes se ignoran.

**Figura 11. Entregas del webhook de Administrativo**

<img src="img/stripe-entregasdeeventos-admin.png" alt="Entregas del webhook de Administrativo" width="760" />

Los eventos `checkout.session.completed` y `customer.subscription.created` se entregaron al endpoint de Administrativo con respuesta HTTP 200.

**Figura 12. Evento del propio proyecto**

<img src="img/stripe-active-admin.png" alt="Evento del propio proyecto" width="760" />

Para el pago de Administrativo, el backend responde `{"received": true, "result": "updated:active"}`: aplicó la suscripción y activó el plan.

**Figura 13. Evento de otro proyecto**

<img src="img/stripe-ignored-admin.png" alt="Evento de otro proyecto" width="760" />

El pago de Estudiantes también llegó a este endpoint; Administrativo responde `{"received": true, "result": "ignored"}` y no modifica ninguna cuenta.

**Figura 14. Panel de Stripe en entorno de prueba**

<img src="img/stripe-dashboard.png" alt="Panel de Stripe en entorno de prueba" width="760" />

El panel muestra el aviso «Estás haciendo pruebas en un entorno de prueba», por lo que ningún pago fue real. El volumen bruto del día es MXN 198.00, que coincide con las dos suscripciones de prueba de MXN 99.00 que aparecen en los webhooks.

## 4. Prueba de humo contra el despliegue

Reporte generado por `scripts/smoke_test.py` contra el backend desplegado de Administrativo, con el token de una cuenta de prueba con rol admin (archivo completo: `smoke_20261130_admin_render.txt`).

| Estado | Comprobación | Resultado |
| :--- | :--- | :--- |
| OK | GET /health | mcp-admin |
| OK | GET /me | rol=admin, plan=free |
| OK | MCP list_tools | 4 herramientas anunciadas |
| OK | MCP get_user_profile | identidad, rol y plan coinciden con /me |
| OK | MCP get_subscription_status | la herramienta devolvió plan y estado de suscripción |
| OK | MCP query_admin_indicators | consulta al dataset sintético correcta |
| OK | POST /chat | el asistente devolvió texto |
| OK | POST /billing/portal | HTTP 404 sin cliente Stripe |
| OK | Resultado | comprobaciones requeridas correctas |

## 5. Pruebas automáticas e integración continua

- Ejecución local sobre `main`: 61 pruebas aprobadas y 1 omitida (requiere MongoDB local).
- GitHub Actions ejecuta en cada Pull Request las pruebas de los dos backends, la compilación de los dos frontends y una comprobación de que el código común de ambos servicios no diverge. Las cinco comprobaciones son obligatorias para unir a `main`.

## 6. Limitaciones y pendientes

- **Premium todavía no desbloquea funciones.** El plan se contrata y se refleja en la cuenta, pero ninguna herramienta decide según el plan. Las herramientas exclusivas de Premium (pronóstico de demanda y detección de anomalías) se incorporan en el Avance 3.
- **Portal de suscripción:** no se incluye una captura útil del portal de gestión de Stripe; queda pendiente.
- **Servicios gratuitos:** Render duerme los backends tras 15 minutos sin uso (la primera respuesta tarda cerca de un minuto), y Neon y Atlas tienen límites de almacenamiento.
- **Seguridad del demo:** MongoDB Atlas permite acceso desde cualquier IP porque Render gratuito no tiene IP fija, y la confirmación de correo de Supabase está desactivada. Ambas decisiones se documentan en el README.
- **Un solo proyecto de Supabase** para las dos aplicaciones (decisión documentada en el README, con la alternativa para un proyecto real).
- **Datos y cuentas de prueba:** los datasets son sintéticos y las cuentas, correos y tarjetas son de prueba.

## 7. Cómo reproducir

1. Abre <https://duobot-admin.onrender.com/health> y espera `{"status":"ok"}`. Si el servicio estaba dormido, puede tardar cerca de un minuto.
2. Abre <https://admin-beta-tan-43.vercel.app>, regístrate (la confirmación por correo está desactivada) o inicia sesión con las cuentas de prueba enviadas por correo.
3. Pregunta en el chat, por ejemplo: «Dame los indicadores de matrícula del año 2024, con énfasis en marzo para la carrera 02.»
4. Abre «Mejorar a Premium» con una cuenta de plan gratuito. Prueba primero la tarjeta `4000 0000 0000 0002` (rechazada) y luego `4242 4242 4242 4242`, con una fecha futura, cualquier CVC y datos inventados.
5. Para repetir la prueba de humo, sigue la sección 11 de [`docs/README_TECNICO.md`](../README_TECNICO.md) y la sección 7 de [`docs/DESPLIEGUE.md`](../DESPLIEGUE.md).

> [!NOTE]
> **Sobre las capturas:** los correos que se ven pertenecen a cuentas de prueba. Las capturas de salud del servicio y la de rol de administrador están recortadas a la zona relevante; los originales se conservan en [`img/`](img/).

---

<div align="center"><sub><a href="README.md">← Índice de evidencia</a></sub></div>
