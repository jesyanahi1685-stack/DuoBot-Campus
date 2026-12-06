"""Renderiza las gráficas validadas del chat como imágenes para Word."""
from io import BytesIO
from threading import Lock

from matplotlib import rc_context
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from app.charts import ChartSpec


_RENDER_LOCK = Lock()
_COLORS = ("#217a6d", "#245abc", "#7b43a5", "#a85418", "#9b375a")


def render_chart(chart: ChartSpec) -> BytesIO | None:
    if not chart.x.values or not chart.series:
        return None
    if chart.type == "pie" and not any(value > 0 for value in chart.series[0].values):
        return None

    # Cada solicitud tiene su figura. El bloqueo protege las cachés internas de Matplotlib.
    with _RENDER_LOCK, rc_context({"text.parse_math": False, "text.usetex": False}):
        figure = Figure(figsize=(8.8, 4.2), dpi=120, layout="constrained")
        canvas = FigureCanvasAgg(figure)
        axis = figure.subplots()
        axis.set_title(chart.title, fontsize=13, loc="left", pad=14)

        if chart.type == "pie":
            values = chart.series[0].values
            scale = max(values)
            categories = [(str(label), value / scale) for label, value in zip(chart.x.values, values) if value > 0]
            if len(categories) > 12:
                categories.sort(key=lambda category: category[1], reverse=True)
                other = categories[11:]
                categories = [*categories[:11], (f"Otras ({len(other)})", sum(weight for _, weight in other))]
            labels, weights = zip(*categories)
            wedges, _ = axis.pie(
                weights, colors=_COLORS,
                wedgeprops={"linewidth": 1, "edgecolor": "white"},
            )
            axis.legend(wedges, labels, loc="center left", bbox_to_anchor=(1, 0.5), frameon=False)
        else:
            x = chart.x.values if chart.type == "scatter" else list(range(len(chart.x.values)))
            axis.set_xlabel(chart.x.label)
            axis.set_axisbelow(True)
            axis.grid(axis="y", alpha=0.2)
            axis.spines[["top", "right"]].set_visible(False)
            if chart.type != "scatter":
                tick_step = max(1, (len(x) + 8) // 9)
                ticks = list(range(0, len(x), tick_step))
                axis.set_xticks(ticks, [str(chart.x.values[index]) for index in ticks], rotation=20, ha="right")
            bar_width = 0.78 / len(chart.series)
            for index, series in enumerate(chart.series):
                color = _COLORS[index % len(_COLORS)]
                if chart.type == "bar":
                    shift = (index - (len(chart.series) - 1) / 2) * bar_width
                    axis.bar(
                        [position + shift for position in x], series.values,
                        width=bar_width, color=color, label=series.name,
                    )
                elif chart.type == "scatter":
                    axis.scatter(x, series.values, color=color, label=series.name, s=23)
                else:
                    axis.plot(x, series.values, color=color, label=series.name, marker=".", linewidth=2)
            axis.legend(loc="best", frameon=False, fontsize=8)

        image = BytesIO()
        canvas.print_png(image)
        image.seek(0)
        return image
