# Evidencias de la prueba del 30 de noviembre de 2026

Pruebas realizadas en los frontends desplegados en Vercel y los backends de Render. Las capturas usan cuentas sintéticas y ocultan los correos. Las pruebas de humo usaron tokens reales de Supabase, con ambos perfiles en plan Gratuito y el perfil de Administrativo con rol `admin`.

| Comprobación | Resultado observado | Evidencia |
| --- | --- | --- |
| Salud de ambos backends | HTTP 200 y `status: ok` | [Estudiantes](est-00-health.png) · [Administrativo](adm-00-health.png) |
| Formularios de acceso | Ambos abrieron | [Estudiantes](est-01-login.png) · [Administrativo](adm-01-login.png) |
| Chat de Estudiantes | Devolvió 5.000 estudiantes distribuidos en diez carreras. La prueba de humo verificó `query_dataset_summary` directamente por MCP. | [Chat](est-02-chat-dataset.png) |
| Checkout de Estudiantes | Stripe rechazó la primera tarjeta de prueba. Tras el segundo intento, Estudiantes confirmó la activación de Premium. | [Rechazo](est-03-pago-rechazado.png) · [Segundo intento](est-04-pago-ok.png) · [Confirmación](est-05-suscripcionactiva.png) |
| Portal de Estudiantes | Tras activar Premium en modo de prueba, Administrar suscripción abrió el portal de Stripe. | [Plan en el menú](est-02-dashboard.png) · [Confirmación inicial](est-03-premium.png) · [Portal](est-04-portal-stripe.png) |
| Rol en Administrativo | Tras actualizar un perfil de prueba en Neon y recargar, la app mostró `Rol: admin`. | [Rol](adm-02-rol-admin.png) |
| Chat de Administrativo | Para marzo de 2024, carrera 02, devolvió una matrícula de 178 y gastos por $335.385 MXN frente a $231.300 MXN de presupuesto. | [Matrícula](adm-03-indicadores.png) · [Respuesta completa](adm-03-indicadores-completo.png) |
| Aislamiento de planes | Con la misma cuenta, Estudiantes mostró Premium y Administrativo seguía en Gratuito. | [Estudiantes](est-03-premium.png) · [Administrativo en la misma ejecución](adm-04-aislamiento.png) · [Captura adicional de Gratuito](adm-04-plan-gratuito.png) |
| Checkout de Administrativo | Stripe rechazó la primera tarjeta de prueba. La segunda completó el flujo y la app mostró Premium activo. La cuenta de pagos tenía rol `user`. | [Rechazo](adm-05-pago-rechazado.png) · [Segundo intento](adm-06-pago-ok.png) · [Premium](adm-06-suscripcionactiva.png) |
| Webhook de Estudiantes | Las capturas del panel muestran HTTP 200 y respuestas `updated:active` e `ignored`. | [Entregas](stripe-entregasdeeventos-estudiantes.png) · [Activación](stripe-active-estudiantes.png) · [Ignorado](stripe-ignored-estudiantes.png) |
| Webhook de Administrativo | Las capturas del panel muestran HTTP 200 y respuestas `updated:active` e `ignored`. | [Entregas](stripe-entregasdeeventos-admin.png) · [Activación](stripe-active-admin.png) · [Ignorado](stripe-ignored-admin.png) |
| Entorno de Stripe | Panel en modo de prueba. | [Panel](stripe-dashboard.png) |
| Cuenta con rol `user` | Una cuenta distinta pidió los indicadores de 2024. El chat explicó que la consulta requiere el rol administrador. | [Rechazo de permisos](adm-08-permisos-user.png) |
| Pruebas de humo | Las dos finalizaron correctamente. El portal devolvió el 404 esperado para perfiles sin cliente Stripe. | [Estudiantes](smoke_20261130_estudiantes_render.txt) · [Administrativo](smoke_20261130_admin_render.txt) |

La consulta de indicadores cubrió el caso de marzo de 2024. El caso de octubre de 2019 quedó fuera de la prueba.

## Notificación de Premium en Estudiantes

Validación local de la nueva interfaz con una respuesta simulada de confirmación del plan. [Escritorio](est-06-toast-escritorio.png) · [Móvil](est-07-toast-movil.png).
