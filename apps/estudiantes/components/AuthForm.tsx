"use client";

import { useState } from "react";
import GithubIcon from "@hugeicons/core-free-icons/GithubIcon";
import GoogleIcon from "@hugeicons/core-free-icons/GoogleIcon";
import LockKeyIcon from "@hugeicons/core-free-icons/LockKeyIcon";
import Mail01Icon from "@hugeicons/core-free-icons/Mail01Icon";
import { HugeiconsIcon } from "@hugeicons/react";
import type { SupabaseClient } from "@supabase/supabase-js";

const providers = [
  { id: "google", label: "Google", icon: GoogleIcon },
  { id: "github", label: "GitHub", icon: GithubIcon },
] as const;

export default function AuthForm({ supabase }: { supabase: SupabaseClient }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [message, setMessage] = useState<{ text: string; error?: boolean } | null>(null);
  const [loading, setLoading] = useState(false);
  const [redirecting, setRedirecting] = useState(false);
  const busy = loading || redirecting;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (busy) return;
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

  async function signUpWithProvider(provider: (typeof providers)[number]) {
    if (busy) return;
    setRedirecting(true);
    setMessage(null);
    try {
      const { error } = await supabase.auth.signInWithOAuth({
        provider: provider.id,
        options: { redirectTo: new URL("/", window.location.origin).href },
      });
      if (error) throw error;
    } catch {
      setRedirecting(false);
      setMessage({ text: `No pudimos conectar con ${provider.label}. Inténtalo de nuevo.`, error: true });
    }
  }

  const signingIn = mode === "login";

  return (
    <form onSubmit={submit} className="campus-auth" aria-labelledby="auth-title">
      <div>
        <h2 id="auth-title">{signingIn ? "Inicia sesión" : "Crea tu cuenta"}</h2>
        <p className="mt-2 text-sm">{signingIn ? "Usa tu correo y contraseña para continuar." : "Usa tu correo para crear una cuenta."}</p>
      </div>
      <div className="campus-field">
        <label htmlFor="auth-email" className="campus-label">Correo electrónico</label>
        <div className="campus-auth-input">
          <HugeiconsIcon icon={Mail01Icon} size={18} aria-hidden="true" />
          <input
            id="auth-email"
            name="email"
            type="email"
            autoComplete="email"
            placeholder="tu.correo@ejemplo.com"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="campus-control"
          />
        </div>
      </div>
      <div className="campus-field">
        <label htmlFor="auth-password" className="campus-label">Contraseña</label>
        <div className="campus-auth-input">
          <HugeiconsIcon icon={LockKeyIcon} size={18} aria-hidden="true" />
          <input
            id="auth-password"
            name="password"
            type="password"
            autoComplete={signingIn ? "current-password" : "new-password"}
            placeholder={signingIn ? "••••••••" : "Elige una contraseña"}
            aria-describedby={signingIn ? undefined : "auth-password-help"}
            required
            minLength={6}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="campus-control"
          />
        </div>
        {!signingIn && <p id="auth-password-help" className="campus-subtle">Usa al menos 6 caracteres.</p>}
      </div>
      <div className="sr-only" role="status">{busy ? "Procesando la solicitud…" : ""}</div>
      {message && (
        <p role={message.error ? "alert" : "status"} className={`campus-notice campus-notice-${message.error ? "error" : "info"}`}>
          {message.text}
        </p>
      )}
      <button type="submit" disabled={busy} className="campus-button">
        {signingIn ? (loading ? "Iniciando sesión…" : "Iniciar sesión") : (loading ? "Creando cuenta…" : "Crear cuenta")}
      </button>
      <p className="campus-auth-switch">
        {signingIn ? "¿No tienes cuenta?" : "¿Ya tienes cuenta?"}{" "}
        <button
          type="button"
          disabled={busy}
          onClick={() => {
            setMode(signingIn ? "signup" : "login");
            setMessage(null);
          }}
        >
          {signingIn ? "Regístrate" : "Inicia sesión"}
        </button>
      </p>
      {!signingIn && (
        <div className="campus-auth-providers">
          {providers.map((provider) => (
            <button
              key={provider.id}
              type="button"
              className="campus-button campus-button-secondary"
              aria-label={`Registrarse con ${provider.label}`}
              disabled={busy}
              onClick={() => void signUpWithProvider(provider)}
            >
              <HugeiconsIcon icon={provider.icon} size={18} aria-hidden="true" />
              {provider.label}
            </button>
          ))}
        </div>
      )}
    </form>
  );
}
