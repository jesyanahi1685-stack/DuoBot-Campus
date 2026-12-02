function httpOrigin(value) {
  if (!value) return null;
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:" ? url.origin : null;
  } catch {
    return null;
  }
}

/** @type {import('next').NextConfig} */
const nextConfig = {
  async headers() {
    const connectSources = new Set([
      "'self'",
      httpOrigin(process.env.NEXT_PUBLIC_SUPABASE_URL),
      httpOrigin(process.env.NEXT_PUBLIC_API_URL),
    ].filter(Boolean));

    // Checkout and Portal use top-level redirects, so they need no CSP resource sources.
    const reportOnlyPolicy = [
      "default-src 'self'",
      "script-src 'self'",
      "style-src 'self' 'unsafe-inline'",
      "object-src 'none'",
      "frame-src 'none'",
      "frame-ancestors 'none'",
      "base-uri 'self'",
      "form-action 'self'",
      "connect-src " + [...connectSources].join(" "),
    ].join("; ");

    return [{
      source: "/:path*",
      headers: [
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        { key: "X-Frame-Options", value: "DENY" },
        { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=(), usb=()" },
        { key: "Content-Security-Policy-Report-Only", value: reportOnlyPolicy },
      ],
    }];
  },
};

export default nextConfig;
