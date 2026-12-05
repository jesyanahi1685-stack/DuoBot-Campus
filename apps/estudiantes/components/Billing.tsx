"use client";

import { useState } from "react";
import { ArrowUpRight01Icon, CreditCardIcon } from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";
import { API_URL } from "@/lib/config";

type Props = { token: string; plan?: string; inAccount?: boolean };

export default function Billing({ token, plan, inAccount = false }: Props) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const premium = plan === "premium";
  const missingPlan = !plan;
  const label = premium ? "Administrar suscripción" : "Mejorar plan";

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
    <div>
      <button
        type="button"
        onClick={() => go(premium ? "portal" : "checkout")}
        disabled={loading || missingPlan}
        className="campus-menu-row"
      >
        <HugeiconsIcon icon={inAccount ? ArrowUpRight01Icon : CreditCardIcon} size={18} aria-hidden="true" />
        {inAccount ? (loading ? "Redirigiendo…" : label) : (
          <>
            <span>Plan</span>
            <span className="campus-menu-plan">{loading ? "Abriendo…" : premium ? "Administrar" : label}</span>
          </>
        )}
      </button>
      <span className="sr-only" role="status">{loading ? "Abriendo la página de suscripción…" : ""}</span>
      {error && <p className="campus-notice campus-notice-error" role="alert">{error}</p>}
    </div>
  );
}
