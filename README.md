<div align="center">

<p align="center">
  <img src="assets/logo.svg" alt="Logo" width="100">
</p>
<h1 align="center">DuoBot Campus</h1>

### Dos asistentes de IA que convierten los datos del campus en decisiones

Un chatbot para analizar a los **estudiantes** y otro para la **gestión administrativa**.  
Preguntas en lenguaje natural, respuestas con gráficas y modelos de machine learning.

<p>
  <img src="https://img.shields.io/badge/Estado-En%20desarrollo-0ea5e9?style=for-the-badge" alt="Estado: En desarrollo" />
  <img src="https://img.shields.io/badge/Materia-Prog.%20L%C3%B3gica%20y%20Funcional%20%C2%B7%20U4-1e293b?style=for-the-badge" alt="Programación Lógica y Funcional - Unidad 4" />
  <img src="https://img.shields.io/badge/Arquitectura-MCP%20%2B%20API-6366f1?style=for-the-badge" alt="Arquitectura MCP + API IA" />
</p>

<p>
  <a href="#qué-es">¿Qué es?</a> ·
  <a href="#cómo-funciona">Cómo funciona</a> ·
  <a href="#tecnologías">Tecnologías</a> ·
  <a href="#estado-del-proyecto">Estado</a> ·
  <a href="#cómo-revisar">Cómo revisar</a> ·
  <a href="#decisiones-de-diseño-y-limitaciones">Decisiones y limitaciones</a> ·
  <a href="#equipo">Equipo</a> ·
  <a href="#enlaces">Enlaces</a>
</p>

</div>

---

## ¿Qué es?

**DuoBot Campus** es un proyecto integrador de *Programación Lógica y Funcional* (Unidad 4).  
Está conformado por **dos aplicaciones web independientes**, cada una con un chatbot como interfaz principal:

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>DuoBot Estudiantes</h3>
      <p><strong>Para quién:</strong> Personal académico y tutores</p>
      <p><strong>Qué responde:</strong> Desempeño académico, riesgo de deserción y perfiles de estudiantes</p>
      <p><strong>Cómo responde:</strong> Consultas, gráficas y modelos de ML sobre datasets</p>
    </td>
    <td width="50%" valign="top">
      <h3>DuoBot Administrativo</h3>
      <p><strong>Para quién:</strong> Personal administrativo</p>
      <p><strong>Qué responde:</strong> Operación, recursos, matrícula e indicadores administrativos</p>
      <p><strong>Cómo responde:</strong> Consultas, gráficas y modelos de ML sobre datasets</p>
    </td>
  </tr>
</table>

> [!NOTE]
> El usuario escribe una pregunta en lenguaje natural; el chatbot decide qué herramienta usar y responde con datos reales y autorizados: una **tabla**, una **gráfica** o la **predicción de un modelo**.

---

## Cómo funciona

```mermaid
flowchart TD
    U(["Usuario"]) -->|"Pregunta en lenguaje natural"| FE["Chat Web<br/>Next.js · Vercel"]
    FE -->|"JWT de Supabase"| API["Servicio FastAPI + Servidor MCP<br/>Render"]
    API <-->|"Descubre e invoca herramientas MCP"| IA["Claude API<br/>Anthropic"]

    subgraph DATA["Datos, modelos y visualizaciones"]
        direction LR
        PG[("PostgreSQL<br/>Neon · Cuentas y plan")]
        MG[("MongoDB Atlas<br/>Datos analíticos")]
        ML["Modelos ML y Gráficas<br/>scikit-learn · Plotly · Matplotlib"]
    end

    API --> PG
    API --> MG
    API --> ML
```

### Principios de arquitectura

- **MCP como punto central:** El modelo de IA descubre y llama herramientas que consultan el contexto de la aplicación, la cuenta del usuario autenticado y las dos bases de datos.
- **Permisos validados en el servidor:** Cada herramienta valida al usuario del lado del servidor; el chat nunca decide los permisos.
- **Plan gratuito y premium:** Gestión de planes con pagos en modo de prueba mediante Stripe.

---

## Tecnologías

| Capa | Herramientas |
| :--- | :--- |
| **Frontend** | ![Next.js](https://img.shields.io/badge/Next.js-000000?style=flat-square&logo=nextdotjs&logoColor=white) ![Tailwind CSS](https://img.shields.io/badge/Tailwind%20CSS-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white) |
| **Backend e IA** | ![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white) ![MCP Python SDK](https://img.shields.io/badge/MCP%20%28SDK%20Python%29-1e293b?style=flat-square&logo=python&logoColor=white) ![Claude API](https://img.shields.io/badge/Claude%20API-D97757?style=flat-square&logo=anthropic&logoColor=white) |
| **Bases de datos y ORM** | ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white) ![Neon](https://img.shields.io/badge/Neon-00E599?style=flat-square&logo=neon&logoColor=black) ![MongoDB Atlas](https://img.shields.io/badge/MongoDB%20Atlas-47A248?style=flat-square&logo=mongodb&logoColor=white) ![SQLAlchemy + Alembic](https://img.shields.io/badge/SQLAlchemy%20%2B%20Alembic-D71F00?style=flat-square&logo=sqlalchemy&logoColor=white) |
| **Datos, ML y gráficas** | ![pandas](https://img.shields.io/badge/pandas-150458?style=flat-square&logo=pandas&logoColor=white) ![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?style=flat-square&logo=scikitlearn&logoColor=white) ![Plotly](https://img.shields.io/badge/Plotly-3F4F75?style=flat-square&logo=plotly&logoColor=white) ![Matplotlib](https://img.shields.io/badge/Matplotlib-11557C?style=flat-square) |
| **Auth y pagos** | ![Supabase Auth](https://img.shields.io/badge/Supabase%20Auth-3ECF8E?style=flat-square&logo=supabase&logoColor=white) ![Stripe](https://img.shields.io/badge/Stripe-635BFF?style=flat-square&logo=stripe&logoColor=white) |
| **Infraestructura** | ![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white) ![Vercel](https://img.shields.io/badge/Vercel-000000?style=flat-square&logo=vercel&logoColor=white) ![Render](https://img.shields.io/badge/Render-46E3B7?style=flat-square&logo=render&logoColor=black) |

---

## Estado del proyecto

_Última actualización: 28 de noviembre de 2026 (Avance 2)._

- [x] Estructura base del monorepo
- [x] Autenticación con Supabase Auth y validación de JWT y roles en el backend
- [x] PostgreSQL (Neon) para perfiles, roles, planes y suscripciones. MongoDB Atlas para los datos analíticos sintéticos de cada proyecto, ya cargados.
- [x] Tres herramientas MCP del avance 2 por proyecto. Ambos incluyen `get_user_profile` y `get_subscription_status`. Estudiantes incluye `query_dataset_summary` y Administrativo, `query_admin_indicators` (rol `admin`).
- [x] Despliegue de staging: frontends en Vercel, backends en Render, con Neon y Atlas. Ver [guía de despliegue](docs/DESPLIEGUE.md).
- [x] Chat autenticado con Claude e invocación de herramientas MCP, verificado en la aplicación desplegada de Estudiantes
- [x] Stripe en modo de prueba (Checkout, portal y webhook firmado). Verificado en Estudiantes: tarjeta rechazada sin cambio de plan, pago exitoso, webhook con respuesta 200 y plan Premium
- [x] CI para ambos servicios y ambos frontends, con ejecución en verde verificada en el [PR #5](https://github.com/jesyanahi1685-stack/DuoBot-Campus/pull/5)
- [x] Verificar el rol `admin` y la consulta de indicadores en Administrativo, y el rechazo para el rol `user`.
- [x] Verificar las consultas de datos en el chat de ambos proyectos.
- [x] Verificar el aislamiento de planes, el pago en Administrativo y la apertura del portal de Stripe en Estudiantes.
- [x] Adjuntar capturas de las entregas a los dos webhooks de Stripe con HTTP 200, `updated:active` e `ignored`.
- [x] Adjuntar capturas y reportes de la prueba de humo contra los backends desplegados ([índice de evidencia](docs/evidencia2/README.md)).
- [ ] Completar el mínimo de seis herramientas MCP por proyecto, los modelos de ML y las gráficas en el chat (avance 3)
- [ ] Producción final y presentación

---

## Cómo revisar

Recorrido de cinco minutos sobre el despliegue de prueba. Para levantar el proyecto desde cero en local, sigue la [guía técnica](docs/README_TECNICO.md).

> [!IMPORTANT]
> Los backends están en el plan gratuito de Render y **se duermen tras 15 minutos sin uso**. Antes de empezar, abre estos dos enlaces y espera la respuesta `{"status":"ok",...}` (puede tardar cerca de un minuto): [Estudiantes](https://duobot-estudiantes.onrender.com/health) · [Administrativo](https://duobot-admin.onrender.com/health).

1. **Minuto 1.** Abre [Estudiantes](https://estudiantes-theta.vercel.app) y [Administrativo](https://admin-beta-tan-43.vercel.app). Inicia sesión con las cuentas de prueba enviadas por correo (usuario normal y administrador) o regístrate: la confirmación por correo está desactivada para el demo. Arriba debe verse tu correo, rol y plan. El rol `admin` es necesario para consultar indicadores administrativos.
2. **Minuto 2.** En Estudiantes, pregunta «¿Cuál es el resumen académico de los estudiantes del dataset?». En Administrativo, pide indicadores de un año incluido en los datos (2014 a 2025). [Flujo del chat](docs/AUTH_Y_CHAT.md#flujo).
3. **Minutos 3 y 4.** Con una cuenta de plan gratuito, abre **Mejorar a Premium**. Prueba primero la tarjeta rechazada `4000 0000 0000 0002` (el plan no cambia) y luego `4242 4242 4242 4242`, con cualquier fecha futura, CVC y datos inventados. Al volver, el plan pasa a Premium cuando llega el webhook. [Guía de Stripe](docs/PAGOS_STRIPE.md#probar-en-local).
4. **Minuto 5.** Revisa las comprobaciones de CI y el índice de evidencia. [CI](https://github.com/jesyanahi1685-stack/DuoBot-Campus/pull/5/checks) · [Prueba de humo](docs/README_TECNICO.md#11-prueba-de-humo-de-estudiantes-y-administrativo) · [Evidencia](docs/evidencia/README.md).

---

## Decisiones de diseño y limitaciones

### Un solo proyecto de Supabase para las dos aplicaciones

Estudiantes y Administrativo comparten **un único proyecto de Supabase Auth**. Una persona tiene una sola cuenta de inicio de sesión que sirve en ambas apps, pero todo lo demás es independiente por proyecto:

| | Estudiantes | Administrativo |
| :--- | :--- | :--- |
| Inicio de sesión (Supabase) | compartido | compartido |
| Perfil, rol y plan | base PostgreSQL de Estudiantes | base PostgreSQL de Administrativo |
| Cliente y suscripción en Stripe | producto de Estudiantes | producto de Administrativo |

Cada backend crea un perfil propio la primera vez que la persona entra a su app, con rol `user` y plan `free`. Pagar en un proyecto no activa el plan del otro, y las herramientas sensibles validan el rol en la base de datos de **su** proyecto. Los pagos llevan el proyecto en sus metadatos y cada backend ignora los eventos del otro.

**Por qué se decidió así:** la evaluación no pide poblaciones de usuarios separadas, el plan gratuito de Supabase limita los proyectos activos y un segundo proyecto duplica la configuración sin aportar a los requisitos.

**Qué se haría en un proyecto real:** un proyecto de Supabase **por aplicación**, porque con uno compartido:
- un token válido de una app también lo es para el backend de la otra (comparten emisor), y solo la autorización por perfil en el servidor lo contiene;
- las dos poblaciones (personal académico y administrativo) comparten usuarios, política de contraseñas, proveedores de acceso y plantillas de correo;
- una configuración incorrecta o una credencial comprometida afecta a ambas aplicaciones.

**Cómo se migraría (no implementado):** crear un segundo proyecto de Supabase, cambiar `NEXT_PUBLIC_SUPABASE_URL` y la clave pública en Vercel y `SUPABASE_URL` en Render de una de las apps, y redesplegar. El backend valida los tokens con las claves públicas del proyecto indicado, así que no requiere cambios de código. Habría que migrar o volver a registrar a los usuarios de esa app.

### Otras limitaciones conocidas

- **Render gratuito** duerme los servicios tras 15 minutos sin tráfico (primera respuesta de ~1 minuto) y puede reiniciarlos en cualquier momento. Neon y Atlas gratuitos tienen límites de almacenamiento.
- **MongoDB Atlas** permite acceso desde cualquier IP (`0.0.0.0/0`), porque Render gratuito no tiene una IP fija. En producción se usaría una IP estática o red privada.
- **"Confirm email"** de Supabase está desactivado para el demo, porque su correo integrado solo entrega a miembros de la organización y con un límite muy bajo. En producción se activa con un servidor SMTP propio.
- **Stripe** funciona solo en modo de prueba. Para cobrar dinero real hay que activar la cuenta (verificación de identidad y negocio) y usar claves, productos, webhooks y portal en modo real. Ver [guía de pagos](docs/PAGOS_STRIPE.md#para-operar-con-dinero-real-no-se-hace-en-este-proyecto).
- **Datos sintéticos:** los datasets son simulados y no representan un campus real.

---

## Equipo

| Integrante | Proyecto |
| :--- | :--- |
| _Jessika Diaz 23480898_ | DuoBot Estudiantes |
| _Yudel Gonzales 23481438_ | DuoBot Estudiantes |
| _Miranda Alvarez 23480831_ | DuoBot Administrativo |
| _Diego Mireles 23481455_ | DuoBot Administrativo |

---

## Enlaces

| Recurso | Acceso |
| :--- | :--- |
| **Demo Estudiantes** | <https://estudiantes-theta.vercel.app> |
| **Demo Administrativo** | <https://admin-beta-tan-43.vercel.app> |
| **Estado del backend Estudiantes** | <https://duobot-estudiantes.onrender.com/health> |
| **Estado del backend Administrativo** | <https://duobot-admin.onrender.com/health> |
| **Documentación técnica** | [`docs/README_TECNICO.md`](docs/README_TECNICO.md) |
| **Guía de despliegue** | [`docs/DESPLIEGUE.md`](docs/DESPLIEGUE.md) |

> [!TIP]
> Para levantar el proyecto en local, consulta la [documentación técnica](docs/README_TECNICO.md).

---

<div align="center">
  <sub><a href="#duobot-campus">↑ Volver arriba</a></sub>

</div>


### Aporte 1 — Modelos y analítica de Estudiantes

Se añadieron herramientas MCP de gráficas, clustering y riesgo sintético.
Consulta [implementación y pruebas](docs/APORTE1_ESTUDIANTES.md) y [ficha corta del modelo](docs/FICHA_MODELOS_ESTUDIANTES.md).
