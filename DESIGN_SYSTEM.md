# Sistema de diseño de DuoBot Campus

Dark Minimal usa una base de grafito y una sola señal cromática dominante. La marca identifica el área, la acción principal usa verde aqua y el verde petróleo identifica la voz de DuoBot. El chat ocupa el centro de ambas aplicaciones.

## Tokens y temas

| Token | Oscuro | Claro | Uso |
|---|---|---|---|
| `--canvas` | `#09090B` | `#F5F6F7` | Fondo y campos |
| `--surface` | `#111114` | `#FFFFFF` | Formulario y conversación |
| `--raised` | `#18181B` | `#EEF0F2` | Mensajes del usuario y controles secundarios |
| `--line` | `#27272A` | `#DDDFE4` | Divisores y bordes decorativos |
| `--control` | `#696972` | `#737681` | Contornos de controles |
| `--ink` | `#FAFAFA` | `#16171A` | Texto principal |
| `--muted` | `#A1A1AA` | `#525762` | Etiquetas secundarias y ayudas |
| `--action` | `#38E0BC` | `#087568` | Acción principal |
| `--action-hover` | `#73EBCF` | `#065B50` | Acción principal bajo el puntero |
| `--on-action` | `#09251F` | `#FFFFFF` | Texto sobre la acción principal |
| `--focus` | `#38E0BC` | `#087568` | Indicador de foco |
| `--accent` | `#2DD4BF` | `#08776E` | Marca y autor de respuestas |
| `--soft` | `#202025` | `#E7E9ED` | Aviso informativo y controles deshabilitados |
| `--error` / `--error-bg` | `#FDA4AF` / `#2B161C` | `#A12735` / `#FFF0F1` | Error |
| `--warning` / `--warning-bg` | `#FCD78C` / `#2A2115` | `#76520C` / `#FFF4DA` | Advertencia |
| `--success` / `--success-bg` | `#86EFAC` / `#13241B` | `#216342` / `#E9F4EB` | Confirmación |
| `--grid-line` / `--glow` | `#FFFFFF0A` / `#38E0BC10` | `#2027360C` / `#0875680C` | Cuadrícula y halo de fondo |

El tema oscuro es la base. El claro se activa cuando el sistema lo solicita. La cuadrícula de 40 px se desvanece hacia los extremos y queda debajo de superficies opacas. El halo tenue acompaña el encabezado de acceso. Los controles usan un borde propio para cumplir el contraste aunque los divisores decorativos sean discretos.

## Tipografía, espacio y superficies

Usar Geist Sans local en peso 600 para los encabezados, `system-ui, "Segoe UI", sans-serif` para el resto de la interfaz y `ui-monospace, Consolas, monospace` para código. El título de acceso escala de 28 a 40 px, los títulos de formulario y conversación de 22 a 30 px, el cuerpo usa 16 px y las etiquetas y ayudas 14 px. La etiqueta de área usa 11 px y mayúsculas para identificar Estudiantes o Admin en el encabezado.

Usar 4, 8, 12, 16, 24, 32, 48 y 64 px como escala base, bordes de 1 px, radios de 8 px en controles, 12 px en mensajes propios y 14 px en superficies principales. Reservar la sombra para el acceso, con `0 20px 60px #00000038` en oscuro y `0 20px 60px #20273612` en claro.

## Componentes y estados

- **Acceso.** Tarjeta horizontal de hasta 60 rem, traslúcida con desenfoque de fondo: descripción a la izquierda y formulario de acceso o registro a la derecha, sin desplazamiento vertical en escritorio. Bajo 768 px se apila en una columna de hasta 27 rem. Fondo animado GhostFibers (WebGL, de React Bits) solo en la pantalla de acceso; respeta `prefers-reduced-motion` y el tema claro. Sin WebGL2 o sin `backdrop-filter`, la tarjeta queda opaca sobre el fondo liso. Etiquetas persistentes, autocompletado, validación visible y anuncios de error o confirmación.
- **Encabezado.** Marca compacta, área visible y acciones de cuenta existentes. Permitir que la información de cuenta se reorganice en pantallas estrechas.
- **Conversación.** Sin tarjeta: ocupa toda la altura bajo el encabezado, sobre la cuadrícula de fondo, con el área de mensajes desplazable a lo ancho de la ventana y una columna centrada. Mensajes propios en burbuja gris elevada; respuestas sin contenedor, identificadas por autor. Mantener párrafos y saltos; renderizar títulos, negritas, código en línea, listas simples y tablas (con desplazamiento horizontal propio y foco de teclado); el código cercado va en bloques con desplazamiento propio. Mostrar el resto como texto. Estado vacío con saludo y sugerencias.
- **Composición.** Caja de escritura anclada abajo, centrada y con crecimiento automático hasta 12 rem; envío con botón verde aqua de ícono (44 px, nombre accesible “Enviar”) dentro de la caja. Intro envía y Mayús + Intro agrega una línea. Las sugerencias por área rellenan el campo y permiten editar antes del envío. El plan queda debajo de la caja.
- **Estados.** Acción primaria sólida, secundaria con borde y acciones auxiliares de texto. Mantener objetivos de al menos 44 px, foco de 2 px con separación, avisos con texto y anuncios semánticos para carga y error. Respetar `prefers-reduced-motion`.

## Composición y accesibilidad

Estudiantes usa hasta 56 rem, separación base de 24 px y consultas de desempeño estudiantil. Admin admite hasta 62 rem, separación de 16 px y consultas por periodo o carrera. El plan queda después de la conversación en las dos apps.

Validar a 320, 390, 768 y 1440 px, en ambos temas. La barra exterior y la del historial se ocultan visualmente, con desplazamiento disponible por teclado, rueda y tacto. Verificar que el contenido largo se ajuste y que solo los bloques de código y las tablas puedan desplazarse horizontalmente dentro de su contenedor. La meta WCAG AA es 4.5:1 para texto normal y 3:1 para los contornos de controles y el foco. Cada app compila desde su propia raíz y ambas mantienen los mismos tokens y estilos globales.
