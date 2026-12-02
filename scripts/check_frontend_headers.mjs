import assert from "node:assert/strict";

const urls = process.argv.slice(2);
if (!urls.length) {
  console.error("Uso: node scripts/check_frontend_headers.mjs <url> [<url> ...]");
  process.exit(1);
}

const expectedSources = new Set(["'self'"]);
for (const name of ["NEXT_PUBLIC_SUPABASE_URL", "NEXT_PUBLIC_API_URL"]) {
  if (process.env[name]) expectedSources.add(new URL(process.env[name]).origin);
}

for (const url of urls) {
  const response = await fetch(url, { redirect: "error", signal: AbortSignal.timeout(10000) });
  assert(response.ok, `${url} devuelve HTTP ${response.status}`);

  const { headers } = response;
  assert.equal(headers.get("x-content-type-options"), "nosniff");
  assert.equal(headers.get("referrer-policy"), "strict-origin-when-cross-origin");
  assert.equal(headers.get("x-frame-options"), "DENY");
  for (const feature of ["camera", "microphone", "geolocation", "payment", "usb"]) {
    assert(headers.get("permissions-policy")?.split(", ").includes(`${feature}=()`));
  }
  assert.equal(headers.get("content-security-policy"), null);
  const policy = headers.get("content-security-policy-report-only");
  assert(policy, `${url} no publica la CSP en modo informe`);
  const directives = new Map(policy.split("; ").map((value) => {
    const [directive, ...sources] = value.split(" ");
    return [directive, sources];
  }));
  assert.deepEqual(directives.get("default-src"), ["'self'"]);
  assert.deepEqual(directives.get("frame-ancestors"), ["'none'"]);
  assert.deepEqual(new Set(directives.get("connect-src")), expectedSources);

  console.log(`${url} HTTP ${response.status}: cinco encabezados verificados`);
}
