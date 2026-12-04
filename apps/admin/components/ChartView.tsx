import type { CSSProperties } from "react";
import { categoryTicks, linePath, linearScale, pieSlices, type ChartSpec } from "../lib/chart-spec";

const typeNames = {
  bar: "barras",
  line: "líneas",
  scatter: "dispersión",
  pie: "pastel",
};

const tickFormat = new Intl.NumberFormat("es-MX", { maximumSignificantDigits: 4 });
const percentFormat = new Intl.NumberFormat("es-MX", { style: "percent", maximumFractionDigits: 1 });
const seriesColors = ["--campus-chart-a", "--campus-chart-b", "--campus-chart-c", "--campus-chart-d", "--campus-chart-e"];
const width = 480;
const height = 256;
const left = 76;
const right = 444;
const top = 16;
const bottom = 198;

function color(index: number): CSSProperties {
  return { color: `var(${seriesColors[index % seriesColors.length]})` };
}

function tickText(value: number) {
  const absolute = Math.abs(value);
  return absolute >= 1e6 || (absolute > 0 && absolute < .01) ? value.toExponential(1) : tickFormat.format(value);
}

function labelText(value: string | number, length = 10) {
  if (typeof value === "number") return tickText(value);
  const chars = Array.from(value);
  return chars.length > length ? `${chars.slice(0, length - 1).join("")}…` : value;
}

function Legend({ labels }: { labels: string[] }) {
  return (
    <ul className="campus-chart-legend">
      {labels.map((label, index) => (
        <li key={index}><span style={color(index)} aria-hidden="true" />{label}</li>
      ))}
    </ul>
  );
}

function Cartesian({ chart, label }: { chart: ChartSpec; label: string }) {
  const { type, x, series } = chart;
  const y = linearScale(series.flatMap((item) => item.values), bottom, top, type === "bar");
  const scatterX = type === "scatter" ? linearScale(x.values as number[], left, right) : null;
  const band = (right - left) / Math.max(x.values.length, 1);
  const xAt = (index: number) => scatterX?.map(Number(x.values[index])) ?? left + (index + .5) * band;
  const barWidth = Math.min(56, band * .8 / Math.max(series.length, 1));
  const baseline = type === "bar" ? y.map(0) : bottom;
  const xTicks = scatterX
    ? scatterX.ticks.map((tick) => ({ at: scatterX.map(tick), value: tick }))
    : categoryTicks(x.values.length).map((index) => ({ at: xAt(index), value: x.values[index] }));

  return (
    <>
      <svg className="campus-chart-svg" viewBox={`0 0 ${width} ${height}`} role="img" aria-label={label}>
        {y.ticks.map((tick) => (
          <g key={tick}>
            <line className="campus-chart-grid" x1={left} x2={right} y1={y.map(tick)} y2={y.map(tick)} />
            <text x={left - 8} y={y.map(tick)} textAnchor="end" dominantBaseline="middle">{tickText(tick)}</text>
          </g>
        ))}
        <line className="campus-chart-axis" x1={left} x2={right} y1={baseline} y2={baseline} />
        {xTicks.map(({ at, value }, index) => (
          <text key={index} x={at} y={bottom + 19} textAnchor="middle">
            <title>{value}</title>{labelText(value)}
          </text>
        ))}
        <text x={(left + right) / 2} y={height - 11} textAnchor="middle">
          <title>{x.label}</title>{labelText(x.label, 38)}
        </text>
        {series.map((item, index) => {
          const points = item.values.map((value, pointIndex) => [xAt(pointIndex), y.map(value)] as const);
          return (
            <g key={index} style={color(index)}>
              {type === "line" && points.length > 1 && (
                <path d={linePath(points)} fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinejoin="round" />
              )}
              {points.map(([xPoint, yPoint], pointIndex) => type === "bar" ? (
                <rect
                  key={pointIndex}
                  x={xPoint + (index - series.length / 2) * barWidth}
                  y={Math.min(yPoint, baseline)}
                  width={barWidth}
                  height={Math.abs(yPoint - baseline)}
                  fill="currentColor"
                />
              ) : (
                <circle key={pointIndex} cx={xPoint} cy={yPoint} r={type === "scatter" ? 4 : 2.75} fill="currentColor" />
              ))}
            </g>
          );
        })}
      </svg>
      {series.length > 0 && <Legend labels={series.map((item) => item.name)} />}
    </>
  );
}

function Pie({ chart, label }: { chart: ChartSpec; label: string }) {
  const radius = 92;
  const slices = pieSlices(chart.series[0].values, radius);

  return (
    <div className="campus-chart-pie">
      <svg className="campus-chart-svg" viewBox="-100 -100 200 200" role="img" aria-label={label}>
        {slices.map(({ fraction, path }, index) => fraction === 1 ? (
          <circle key={index} r={radius} style={color(index)} fill="currentColor" />
        ) : path && (
          <path key={index} d={path} style={color(index)} fill="currentColor" className="campus-chart-slice" />
        ))}
      </svg>
      <Legend labels={slices.map(({ fraction }, index) => `${chart.x.values[index]} · ${percentFormat.format(fraction)}`)} />
    </div>
  );
}

export default function ChartView({ chart }: { chart: ChartSpec }) {
  const series = chart.type === "pie" ? chart.series.slice(0, 1) : chart.series;
  const label = `${chart.title}, gráfica de ${typeNames[chart.type]}`;
  return (
    <figure className="campus-chart">
      <figcaption className="campus-chart-title">{chart.title}</figcaption>
      {chart.x.values.length === 0 || series.length === 0 ? (
        <p className="campus-chart-empty" role="img" aria-label={`${label}, sin datos`}>Sin datos para graficar.</p>
      ) : chart.type === "pie" ? (
        <Pie chart={chart} label={label} />
      ) : (
        <Cartesian chart={chart} label={label} />
      )}
      <details className="campus-chart-details">
        <summary>Ver datos</summary>
        <div className="campus-chart-table" tabIndex={0} role="region" aria-label={`Datos de ${chart.title}`}>
          <table>
            <thead>
              <tr>
                <th scope="col">{chart.x.label}</th>
                {series.map((item, index) => <th key={index} scope="col">{item.name}</th>)}
              </tr>
            </thead>
            <tbody>
              {chart.x.values.map((value, index) => (
                <tr key={index}>
                  <th scope="row">{value}</th>
                  {series.map((item, itemIndex) => <td key={itemIndex}>{item.values[index]}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </figure>
  );
}
