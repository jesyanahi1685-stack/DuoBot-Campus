"use client";

import { useState } from "react";
import { API_URL } from "@/lib/config";

type Props = { token: string; plan: string; notice: { text: string; tone: "info" | "warning" | "success" } | null };

export default function Billing({ token, plan, notice }: Props) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const premium = plan === "premium";

  async function go(path: "checkout" | "portal") {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_URL}/billing/${path}`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail ?? "No se pudo continuar");
      window.location.href = data.url;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error inesperado");
      setLoading(false);
    }
  }

  return (
    <section className="campus-plan" aria-label="Plan y suscripción">
      <div className="admin-plan-detail">
        <span className={`admin-plan-badge${premium ? " admin-plan-premium" : ""}`}>{premium ? "Premium" : plan === "free" ? "Gratuito" : plan}</span>
        <div><strong>Tu suscripción de Administrativo</strong><p>{premium ? "Administra tu suscripción activa." : "El plan no modifica los permisos de tu rol."}</p></div>
      </div>
      <button
        id="a3-billing-action"
        type="button"
        onClick={() => go(premium ? "portal" : "checkout")}
        disabled={loading}
        className="campus-button campus-button-secondary"
      >
        {loading ? "Redirigiendo…" : premium ? "Administrar suscripción" : "Mejorar a Premium"}
      </button>
      <span className="sr-only" role="status">{loading ? "Abriendo la página de suscripción…" : ""}</span>
      {notice && <p className={`campus-notice campus-notice-${notice.tone}`} role="status">{notice.text}</p>}
      {error && <p className="campus-notice campus-notice-error" role="alert">{error}</p>}
    </section>
  );
}
