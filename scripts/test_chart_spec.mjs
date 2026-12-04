import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const { valid, invalid } = JSON.parse(await readFile(new URL("./fixtures/chart-specs.json", import.meta.url), "utf8"));

for (const app of ["estudiantes", "admin"]) {
  const { parseCharts, parseQuota, quotaExceededMessage, linearScale, categoryTicks, linePath, pieSlices } =
    await import(`../apps/${app}/lib/chart-spec.ts`);

  test(`${app}: accepts all four charts and drops malformed entries`, () => {
    assert.deepEqual(parseCharts(valid), valid);
    const withNumber = (value) => ({ ...valid[0], series: [{ ...valid[0].series[0], values: [value, 1, 2, 3] }] });
    const malformed = [...Object.values(invalid), withNumber(NaN), withNumber(Infinity), withNumber(-Infinity)];
    assert.deepEqual(parseCharts(malformed), []);
    assert.deepEqual(parseCharts([null, ...malformed, ...valid]), valid);
    assert.deepEqual(parseCharts(invalid.notArray), []);
    assert.deepEqual(parseCharts(null), []);
  });

  test(`${app}: accepts minimum, empty and finite extreme data`, () => {
    const zero = { ...valid[0], x: { label: "Carrera", values: ["Una"] }, series: [{ name: "Promedio", values: [0] }] };
    const empty = { ...zero, x: { label: "Carrera", values: [] }, series: [] };
    const pie = { ...valid[3], series: [{ name: "Estudiantes", values: [Number.MAX_VALUE, 0, Number.MAX_VALUE] }] };
    assert.deepEqual(parseCharts([zero, empty, pie]), [zero, empty, pie]);
  });

  test(`${app}: validates the daily quota counters`, () => {
    const quota = { limit: 10, used: 4, remaining: 6 };
    assert.deepEqual(parseQuota(quota), quota);
    assert.deepEqual(parseQuota({ limit: 10, used: 10, remaining: 0 }), { limit: 10, used: 10, remaining: 0 });
    for (const input of [null, [], 20, {}, { limit: 10, used: 4 }, { ...quota, limit: "10" },
      { ...quota, limit: Infinity }, { ...quota, used: -1 }, { ...quota, remaining: 6.5 }]) {
      assert.equal(parseQuota(input), null);
    }
    assert.equal(quotaExceededMessage(10), "Alcanzaste tu límite diario de 10 mensajes. Se restablece a medianoche (hora de Monterrey). Con el plan Premium tienes más mensajes.");
    assert.equal(quotaExceededMessage("10"), "Alcanzaste tu límite diario de mensajes. Se restablece a medianoche (hora de Monterrey). Con el plan Premium tienes más mensajes.");
  });

  test(`${app}: scales, ticks and paths handle zero, negative and extreme values`, () => {
    const zero = linearScale([0], 100, 0, true);
    assert.equal(zero.map(0), 100);
    assert.equal(zero.ticks[0], 0);
    assert.equal(linearScale([7], 0, 100).map(7), 50);
    const negative = linearScale([-8, -4], 100, 0, true);
    assert.equal(negative.map(-8), 100);
    assert.equal(negative.map(-4), 50);
    assert.equal(negative.map(0), 0);
    const symmetric = linearScale([-Number.MAX_VALUE, Number.MAX_VALUE], 0, 100);
    assert.equal(symmetric.map(0), 50);
    assert.equal(symmetric.map(Number.MAX_VALUE), 100);
    assert.ok(symmetric.ticks.every(Number.isFinite));
    assert.deepEqual(categoryTicks(1), [0]);
    assert.deepEqual(categoryTicks(200), [0, 50, 100, 149, 199]);
    assert.equal(linePath([[10, 20]]), "M10 20");
    assert.equal(linePath([[10, 20], [30, 40]]), "M10 20 L30 40");
    assert.deepEqual(pieSlices([0, 4], 10), [{ fraction: 0, path: "" }, { fraction: 1, path: "" }]);
    const slices = pieSlices([Number.MAX_VALUE, Number.MAX_VALUE], 10);
    assert.deepEqual(slices.map(({ fraction }) => fraction), [.5, .5]);
    assert.ok(slices.every(({ path }) => path.startsWith("M0 0 L") && !/NaN|Infinity/.test(path)));
  });
}

test("both apps have byte-identical chart code", async () => {
  for (const file of ["lib/chart-spec.ts", "components/ChartView.tsx"]) {
    const [student, admin] = await Promise.all(
      ["estudiantes", "admin"].map((app) => readFile(new URL(`../apps/${app}/${file}`, import.meta.url))),
    );
    assert.deepEqual(student, admin, file);
  }
});
