<div align="center">

<img src="img/logo.png" alt="Logo DuoBot Campus" width="96" />

# Evidencia del Avance 2

<sub>DuoBot Campus · Pruebas del 30 de noviembre de 2026 sobre el despliegue de prueba</sub>

</div>

---

## Informes

| Proyecto | Informe | Demo | Estado del backend |
| :--- | :--- | :--- | :--- |
| **Estudiantes** | [`estudiantes.md`](estudiantes.md) | <https://estudiantes-theta.vercel.app> | <https://duobot-estudiantes.onrender.com/health> |
| **Administrativo** | [`administrativo.md`](administrativo.md) | <https://admin-beta-tan-43.vercel.app> | <https://duobot-admin.onrender.com/health> |

Cada informe incluye el cumplimiento punto por punto de los requisitos del Avance 2, las capturas con su explicación, la prueba de humo, las limitaciones y los pasos para reproducir la revisión. También existen en Word (`Informe_Evidencias_DuoBot_*_Avance2.docx`) para la entrega por correo.

## Reportes de la prueba de humo

Generados con [`scripts/smoke_test.py`](../../scripts/smoke_test.py) contra los backends desplegados, con tokens de cuentas de prueba (no se guardan en el reporte).

- [`smoke_20261130_estudiantes_render.txt`](smoke_20261130_estudiantes_render.txt): Estudiantes
- [`smoke_20261130_admin_render.txt`](smoke_20261130_admin_render.txt): Administrativo

## Capturas

Las capturas están en [`img/`](img/) y se numeran por proyecto (`est-`, `adm-`) y flujo (salud, inicio de sesión, chat, pagos); las de `stripe-` muestran las entregas de webhooks.

- Los correos que se ven pertenecen a cuentas de prueba, y todas las tarjetas son de prueba de Stripe.
- Las capturas de salud del servicio y la de rol de administrador tienen una versión recortada (`*-recorte.png`) que se usa en los informes; el original se conserva.
- `adm-03-indicadores-completo.png` se publicó antes del rediseño de la interfaz (tema claro, correo ocultado).
- [`img/archivo/`](img/archivo/) conserva capturas anteriores que ya no se usan en los informes: `est-03-premium.png` y `est-04-portal-stripe.png` (la página del portal de Stripe aparece en blanco, por lo que no sirve como evidencia), `est-06-toast-escritorio.png` y `est-07-toast-movil.png` (validación local del aviso de Premium con una respuesta simulada) y `adm-04-aislamiento.png`.

## Pendientes de evidencia

- Captura útil del portal de gestión de suscripción de Stripe.
- Evidencias del Avance 3: herramientas MCP adicionales, gráficas en el chat y modelos de machine learning.
