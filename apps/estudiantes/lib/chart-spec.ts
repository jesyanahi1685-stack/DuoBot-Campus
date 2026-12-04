export type ChartSpec = {
  type: "bar" | "line" | "scatter" | "pie";
  title: string;
  x: { label: string; values: (string | number)[] };
  series: { name: string; values: number[] }[];
};

export type ChatQuota = { limit: number; used: number; remaining: number };

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

function isCount(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
}

function isChart(value: unknown): value is ChartSpec {
  if (!isRecord(value) || typeof value.title !== "string" || !isRecord(value.x)) return false;
  const { type, x, series } = value;
  if (type !== "bar" && type !== "line" && type !== "scatter" && type !== "pie") return false;
  if (typeof x.label !== "string" || !Array.isArray(x.values) || x.values.length > 200) return false;

  const points = Array.from(x.values);
  if (!points.every((point) => isFiniteNumber(point) || (type !== "scatter" && typeof point === "string"))) {
    return false;
  }
  if (!Array.isArray(series)) return false;

  const validSeries = Array.from(series).every((item) =>
    isRecord(item) && typeof item.name === "string" && Array.isArray(item.values) &&
    item.values.length === points.length &&
    Array.from(item.values).every((point) => isFiniteNumber(point) && (type !== "pie" || point >= 0))
  );
  return validSeries && (type !== "pie" || (series[0]?.values.some((point: number) => point > 0) ?? false));
}

export function parseCharts(value: unknown): ChartSpec[] {
  return Array.isArray(value) ? value.filter(isChart) : [];
}

export function parseQuota(value: unknown): ChatQuota | null {
  if (!isRecord(value)) return null;
  const { limit, used, remaining } = value;
  return isCount(limit) && isCount(used) && isCount(remaining) ? { limit, used, remaining } : null;
}

export function quotaExceededMessage(limit: unknown): string {
  const allowance = isCount(limit) ? ` de ${limit} mensajes` : " de mensajes";
  return `Alcanzaste tu límite diario${allowance}. Se restablece a medianoche (hora de Monterrey). Con el plan Premium tienes más mensajes.`;
}

export function linearScale(values: readonly number[], start: number, end: number, includeZero = false) {
  let min = 0;
  let max = 0;
  if (!includeZero && values.length > 0) min = max = values[0];
  for (const value of values) {
    min = Math.min(min, value);
    max = Math.max(max, value);
  }
  if (min === max && includeZero) max = 1;

  const span = max - min;
  const divisor = Number.isFinite(span) ? 1 : Math.max(Math.abs(min), Math.abs(max));
  const low = min / divisor;
  const spanScaled = max / divisor - low;

  function map(value: number) {
    const ratio = spanScaled === 0 ? 0.5 : (value / divisor - low) / spanScaled;
    return start + (end - start) * ratio;
  }

  const ticks = min === max ? [min] : [0, .25, .5, .75, 1].map((part) => {
    // Convex combinations avoid overflow when the bounds have opposite signs.
    return min * (1 - part) + max * part;
  });
  return { map, ticks: [...new Set(ticks)] };
}

export function categoryTicks(count: number, maxLabels = 5): number[] {
  if (count <= maxLabels) return Array.from({ length: count }, (_, index) => index);
  return Array.from({ length: maxLabels }, (_, index) => Math.round(index * (count - 1) / (maxLabels - 1)));
}

export function linePath(points: readonly (readonly [number, number])[]): string {
  return points.map(([x, y], index) => `${index === 0 ? "M" : "L"}${x} ${y}`).join(" ");
}

export function pieSlices(values: readonly number[], radius: number) {
  const max = Math.max(...values);
  const weights = values.map((value) => value / max);
  const total = weights.reduce((sum, value) => sum + value, 0);
  let angle = -Math.PI / 2;

  return weights.map((weight) => {
    const fraction = weight / total;
    const start = angle;
    angle += fraction * 2 * Math.PI;
    const point = (at: number) => `${radius * Math.cos(at)} ${radius * Math.sin(at)}`;
    const path = fraction > 0 && fraction < 1
      ? `M0 0 L${point(start)} A${radius} ${radius} 0 ${fraction > .5 ? 1 : 0} 1 ${point(angle)} Z`
      : "";
    return { fraction, path };
  });
}
