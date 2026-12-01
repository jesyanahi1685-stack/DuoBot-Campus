# Evidencias de la prueba del 30 de noviembre de 2026

Pruebas realizadas en los frontends desplegados en Vercel y los backends de Render. Las capturas usan cuentas sintéticas y ocultan los correos. Las pruebas de humo usaron tokens reales de Supabase, con ambos perfiles en plan Gratuito y el perfil de Administrativo con rol `admin`.

| Comprobación | Resultado observado | Evidencia |
| --- | --- | --- |
| Salud de ambos backends | HTTP 200 y `status: ok` | [Estudiantes](est-00-health.png) · [Administrativo](adm-00-health.png) |
| Formularios de acceso | Ambos abrieron | [Estudiantes](est-01-login.png) · [Administrativo](adm-01-login.png) |
| Chat de Estudiantes | Devolvió 5.000 estudiantes distribuidos en diez carreras. La prueba de humo verificó `query_dataset_summary` directamente por MCP. | [Chat](est-02-chat-dataset.png) |
| Portal de Estudiantes | Tras activar Premium en modo de prueba, Administrar suscripción abrió el portal de Stripe. | [Premium](est-03-premium.png) · [Portal](est-04-portal-stripe.png) |
| Rol en Administrativo | Tras actualizar un perfil de prueba en Neon y recargar, la app mostró `Rol: admin`. | [Rol](adm-02-rol-admin.png) |
| Chat de Administrativo | Para marzo de 2024, carrera 02, devolvió una matrícula de 178 y gastos por $335.385 MXN frente a $231.300 MXN de presupuesto. | [Indicadores](adm-03-indicadores.png) |
| Aislamiento de planes | Con la misma cuenta, Estudiantes mostró Premium y Administrativo seguía en Gratuito. | [Estudiantes](est-03-premium.png) · [Administrativo](adm-04-plan-gratuito.png) |
| Checkout de Administrativo | Stripe rechazó la primera tarjeta de prueba. La segunda completó el flujo y la app mostró Premium activo. La cuenta de pagos tenía rol `user`. | [Rechazo](adm-05-pago-rechazado.png) · [Premium](adm-06-pago-ok.png) |
| Entregas de webhooks | Pendiente capturar el HTTP 200 y los cuerpos `updated:active` e `ignored` en el panel de Stripe. El navegador abrió el inicio de sesión del panel. | Pendiente |
| Cuenta con rol `user` | Una cuenta distinta pidió los indicadores de 2024. El chat explicó que la consulta requiere el rol administrador. | [Rechazo de permisos](adm-08-permisos-user.png) |
| Pruebas de humo | Las dos finalizaron correctamente. El portal devolvió el 404 esperado para perfiles sin cliente Stripe. | [Estudiantes](smoke_20261130_estudiantes_render.txt) · [Administrativo](smoke_20261130_admin_render.txt) |

La consulta de indicadores cubrió el caso de marzo de 2024. El caso de octubre de 2019 quedó fuera de la prueba.
