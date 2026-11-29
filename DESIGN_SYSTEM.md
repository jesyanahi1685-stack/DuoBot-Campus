# Sistema de diseño de DuoBot Campus

La señalización de un campus inspira la identidad visual. El encabezado muestra la marca y el área en texto. En el acceso, una pieza tipográfica azul explica el propósito del espacio. Dentro de cada aplicación, la conversación es la superficie principal.

## Color y contraste

| Token | Tema claro | Tema oscuro | Uso |
|---|---|---|---|
| `--canvas` | `#F4F7F6` | `#121F25` | Fondo |
| `--surface` | `#FFFFFF` | `#192B34` | Formularios y conversación |
| `--ink` | `#192831` | `#EDF6F5` | Texto principal |
| `--muted` | `#4D5F67` | `#B2C5C9` | Ayuda y texto secundario |
| `--brand` | `#214E67` | `#214E67` | Marca y panel de acceso |
| `--action` | `#214E67` | `#A7D4E7` | Acción primaria y mensajes propios |
| `--action-hover` | `#173F55` | `#C1E4F1` | Acción primaria bajo el puntero |
| `--on-action` | `#FFFFFF` | `#112B39` | Texto de acción |
| `--focus` | `#087A75` | `#73D8CA` | Foco de teclado |
| `--line` | `#D5DEDE` | `#3B5159` | Divisor estructural |
| `--control` | `#71848A` | `#829CA3` | Contorno de controles |
| `--soft` | `#E9F2F0` | `#223D42` | Respuesta del asistente y avisos informativos |
| `--error` / `--error-bg` | `#A12735` / `#FFF0F1` | `#FFB6BC` / `#432831` | Error |
| `--warning` / `--warning-bg` | `#76520C` / `#FFF4DA` | `#F6D489` / `#3B3224` | Advertencia |
| `--success` / `--success-bg` | `#216342` / `#E9F4EB` | `#A5E1B8` / `#213D32` | Confirmación |

El tema sigue la preferencia del sistema. El panel de acceso mantiene azul mineral con texto blanco y texto auxiliar `#E0F0F4`. Para WCAG AA, verificar al menos 4.5:1 para texto normal y 3:1 para los límites necesarios de los controles y sus indicadores de foco.

## Tipografía, espaciado y superficies

Usar `system-ui, "Segoe UI", sans-serif`. El título de acceso escala entre 28 y 60 px. Los títulos de formulario y conversación escalan entre 22 y 30 px. El cuerpo usa 16 px, las etiquetas y la ayuda 14 px y los autores de mensajes 13 px. Los mensajes usan interlineado 1.6, se limitan a 70 caracteres aproximados por línea y permiten partir cadenas largas.

La escala base usa 4, 8, 12, 16, 24, 32, 48 y 64 px. Usar radios de 8 px en controles, 12 px en mensajes y plan, 14 px en conversación y 18 px en el acceso. Los contornos tienen 1 px. La sombra se reserva para el acceso y es `0 16px 40px #19283112` en claro y `0 16px 40px #00000033` en oscuro.

## Componentes y estados

- **Encabezado.** Marca, nombre del área y contexto de cuenta cuando exista sesión.
- **Botones.** Usar el primario sólido para acceso y envío, el botón con borde para sugerencias y plan, y la acción de texto para cambiar de modo o cerrar sesión. Mantener al menos 44 px de altura. Los estados incluyen foco, hover, pulsado, deshabilitado y espera con texto explícito.
- **Campos.** Usar etiquetas persistentes, autocompletado acorde con el modo, validación nativa y mensajes comprensibles. Mostrar el foco con un contorno de 2 px y separación.
- **Tarjetas y avisos.** Agrupar conversación y plan en superficies independientes. Mantener el plan en segundo plano. Combinar texto y color para espera, error, cancelación y confirmación.
- **Mensajes.** Identificar a cada autor por nombre. Conservar saltos de línea y la posición de lectura cuando la persona se aleje del final. Las sugerencias rellenan el campo y permiten editar antes del envío. Intro envía y Mayús + Intro añade una línea.
- **Accesibilidad.** Navegación por teclado, regiones de conversación y estado, avisos de error y respeto por `prefers-reduced-motion`. Comprobar ambos temas, textos largos y ampliación durante revisiones.

## Composición y responsive

El acceso usa dos columnas desde 768 px y se apila en móvil. A 420 px o menos, el botón de envío pasa debajo del campo. Probar a 320 px, 390 × 844, 768 px y 1440 × 900. Cada aplicación conserva su raíz de compilación y los dos `globals.css` usan los mismos estilos y tokens.

**Estudiantes.** La conversación ocupa hasta 56 rem, con 24 px de separación base y ejemplos sobre desempeño estudiantil.

**Admin.** La conversación admite hasta 62 rem y usa 16 px de separación base. Los ejemplos se refieren a la operación del campus. Su composición contiene únicamente los flujos de conversación, cuenta y plan.
