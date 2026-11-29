"use client";

import { useState } from "react";
import type { SupabaseClient } from "@supabase/supabase-js";

export default function AuthForm({ supabase }: { supabase: SupabaseClient }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [message, setMessage] = useState<{ text: string; error?: boolean } | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setMessage(null);
    const { error, data } =
      mode === "login"
        ? await supabase.auth.signInWithPassword({ email, password })
        : await supabase.auth.signUp({ email, password });
    setLoading(false);
    if (error) {
      const messages: Record<string, string> = {
        invalid_credentials: "Revisa tu correo y contraseña e inténtalo de nuevo.",
        email_not_confirmed: "Confirma tu correo antes de iniciar sesión.",
        user_already_exists: "Ya existe una cuenta con ese correo. Intenta iniciar sesión.",
        weak_password: "Elige una contraseña más segura e inténtalo de nuevo.",
        over_email_send_rate_limit: "Espera unos minutos antes de pedir otro correo.",
        over_request_rate_limit: "Espera unos minutos antes de volver a intentarlo.",
      };
      setMessage({
        text: (error.code && messages[error.code]) || (mode === "login"
          ? "No pudimos iniciar sesión. Inténtalo de nuevo."
          : "No pudimos crear tu cuenta. Inténtalo de nuevo."),
        error: true,
      });
    } else if (mode === "signup" && !data.session) {
      setMessage({ text: "Revisa tu correo para confirmar la cuenta." });
    }
  }

  const signingIn = mode === "login";

  return (
    <form onSubmit={submit} className="campus-auth" aria-labelledby="auth-title">
      <div>
        <span className="admin-eyebrow">Acceso a Administrativo</span>
        <h2 id="auth-title">{signingIn ? "Inicia sesión" : "Crea tu cuenta"}</h2>
        <p className="mt-2 text-sm">{signingIn ? "Accede a tu espacio de trabajo con tu cuenta DuoBot." : "Registra tu cuenta para acceder al portal administrativo."}</p>
      </div>
      <div className="campus-field">
        <label htmlFor="auth-email" className="campus-label">Correo electrónico</label>
        <input
          id="auth-email"
          name="email"
          type="email"
          placeholder="correo@ejemplo.com"
          autoComplete="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          disabled={loading}
          className="campus-control"
        />
      </div>
      <div className="campus-field">
        <label htmlFor="auth-password" className="campus-label">Contraseña</label>
        <input
          id="auth-password"
          name="password"
          type="password"
          autoComplete={signingIn ? "current-password" : "new-password"}
          aria-describedby={signingIn ? undefined : "auth-password-help"}
          required
          minLength={6}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          disabled={loading}
          className="campus-control"
        />
        {!signingIn && <p id="auth-password-help" className="campus-subtle">Usa al menos 6 caracteres.</p>}
      </div>
      <div className="sr-only" role="status">{loading ? "Procesando la solicitud…" : ""}</div>
      {message && (
        <p role={message.error ? "alert" : "status"} className={`campus-notice campus-notice-${message.error ? "error" : "info"}`}>
          {message.text}
        </p>
      )}
      <button type="submit" disabled={loading} className="campus-button">
        {signingIn ? (loading ? "Iniciando sesión…" : "Iniciar sesión") : (loading ? "Creando cuenta…" : "Crear cuenta")}
      </button>
      <button
        type="button"
        disabled={loading}
        onClick={() => {
          setMode(signingIn ? "signup" : "login");
          setMessage(null);
        }}
        className="campus-button campus-button-text justify-self-start"
      >
        {signingIn ? "¿No tienes cuenta? Regístrate" : "¿Ya tienes cuenta? Inicia sesión"}
      </button>
    </form>
  );
}
