"use client";

import { useState, type FormEvent } from "react";
import LockKeyIcon from "@hugeicons/core-free-icons/LockKeyIcon";
import Mail01Icon from "@hugeicons/core-free-icons/Mail01Icon";
import ViewIcon from "@hugeicons/core-free-icons/ViewIcon";
import ViewOffIcon from "@hugeicons/core-free-icons/ViewOffIcon";
import { HugeiconsIcon } from "@hugeicons/react";
import { isAuthApiError, isAuthRetryableFetchError, type SupabaseClient } from "@supabase/supabase-js";

const MIN_PASSWORD_LENGTH = 8;
const providers = [
  { id: "google", label: "Google", scopes: undefined },
  { id: "azure", label: "Microsoft", scopes: "email" },
] as const;

const authErrors: Record<string, string> = {
  invalid_credentials: "El correo o la contraseña son incorrectos. Revísalos e inténtalo de nuevo.",
  email_not_confirmed: "Confirma tu correo antes de iniciar sesión.",
  email_exists: "Ya existe una cuenta con ese correo. Intenta iniciar sesión.",
  user_already_exists: "Ya existe una cuenta con ese correo. Intenta iniciar sesión.",
  weak_password: "Elige una contraseña más segura e inténtalo de nuevo.",
  over_email_send_rate_limit: "Has solicitado demasiados correos. Espera unos minutos e inténtalo de nuevo.",
  over_request_rate_limit: "Has hecho demasiados intentos. Espera unos minutos e inténtalo de nuevo.",
  request_timeout: "La conexión tardó demasiado. Inténtalo de nuevo.",
};

function friendlyAuthError(error: unknown, fallback: string) {
  if (isAuthRetryableFetchError(error) || error instanceof TypeError) {
    return "No pudimos conectarnos. Revisa tu conexión e inténtalo de nuevo.";
  }
  if (isAuthApiError(error)) {
    return (error.code && authErrors[error.code])
      || (error.status === 429 ? authErrors.over_request_rate_limit : fallback);
  }
  return fallback;
}

function ProviderLogo({ provider }: { provider: (typeof providers)[number]["id"] }) {
  if (provider === "azure") {
    return (
      <svg width="19" height="19" viewBox="0 0 24 24" aria-hidden="true">
        <path fill="#F25022" d="M1 1h10v10H1z" />
        <path fill="#7FBA00" d="M13 1h10v10H13z" />
        <path fill="#00A4EF" d="M1 13h10v10H1z" />
        <path fill="#FFB900" d="M13 13h10v10H13z" />
      </svg>
    );
  }
  return (
    <svg width="19" height="19" viewBox="0 0 48 48" aria-hidden="true">
      <path fill="#4285F4" d="M43.6 24.5c0-1.4-.1-2.8-.4-4.1H24v7.8h11a9.4 9.4 0 0 1-4.1 6.1v5h6.6c3.9-3.6 6.1-8.8 6.1-14.8z" />
      <path fill="#34A853" d="M24 44c5.5 0 10.1-1.8 13.5-4.9l-6.6-5a12.3 12.3 0 0 1-18.3-6.4H5.8v5.2A20 20 0 0 0 24 44z" />
      <path fill="#FBBC05" d="M12.6 27.7a12 12 0 0 1 0-7.4v-5.2H5.8a20 20 0 0 0 0 17.8l6.8-5.2z" />
      <path fill="#EA4335" d="M24 12c3 0 5.7 1 7.8 3.1l5.8-5.8A19.1 19.1 0 0 0 24 4 20 20 0 0 0 5.8 15.1l6.8 5.2A12 12 0 0 1 24 12z" />
    </svg>
  );
}

function PasswordField({
  name, label, autoComplete, placeholder, value, onChange, error, showLength,
}: {
  name: "password" | "confirmation";
  label: string;
  autoComplete: "current-password" | "new-password";
  placeholder: string;
  value: string;
  onChange: (value: string) => void;
  error?: string;
  showLength?: boolean;
}) {
  const [visible, setVisible] = useState(false);
  const id = `auth-${name}`;
  const meetsLength = value.length >= MIN_PASSWORD_LENGTH;
  const description = [showLength && `${id}-help`, error && `${id}-error`].filter(Boolean).join(" ");

  return (
    <div className="campus-field">
      <label htmlFor={id} className="campus-label">{label}</label>
      <div className="campus-auth-input campus-auth-password">
        <HugeiconsIcon icon={LockKeyIcon} size={18} aria-hidden="true" />
        <input
          id={id}
          name={name}
          type={visible ? "text" : "password"}
          autoComplete={autoComplete}
          placeholder={placeholder}
          aria-describedby={description || undefined}
          aria-invalid={error ? true : undefined}
          required
          minLength={MIN_PASSWORD_LENGTH}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          className="campus-control"
        />
        <button
          type="button"
          className="campus-auth-reveal"
          aria-label={visible ? `Ocultar ${label.toLowerCase()}` : `Mostrar ${label.toLowerCase()}`}
          aria-controls={id}
          onClick={() => setVisible(!visible)}
        >
          <HugeiconsIcon icon={visible ? ViewOffIcon : ViewIcon} size={18} aria-hidden="true" />
        </button>
      </div>
      {showLength && (
        <p id={`${id}-help`} className="campus-auth-length" data-met={meetsLength} aria-live="polite">
          <span aria-hidden="true">{meetsLength ? "✓" : "○"}</span>
          {meetsLength ? "Longitud mínima cumplida." : `Usa al menos ${MIN_PASSWORD_LENGTH} caracteres.`}
        </p>
      )}
      {error && <p id={`${id}-error`} className="campus-auth-field-error" role="alert">{error}</p>}
    </div>
  );
}

const nameFields = [
  { name: "first_name", label: "Nombre", autoComplete: "given-name", placeholder: "María" },
  { name: "last_name", label: "Apellido", autoComplete: "family-name", placeholder: "García" },
] as const;

type Field = (typeof nameFields)[number]["name"] | "email" | "password" | "confirmation";

export default function AuthForm({ supabase }: { supabase: SupabaseClient }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [fieldError, setFieldError] = useState<{ field: Field; text: string } | null>(null);
  const [message, setMessage] = useState<{ text: string; error?: boolean } | null>(null);
  const [pending, setPending] = useState<"credentials" | "google" | "azure" | null>(null);
  const signingIn = mode === "login";
  const busy = pending !== null;
  const errorFor = (field: Field) => fieldError?.field === field ? fieldError.text : undefined;

  function clearFieldError(field: Field) {
    if (fieldError?.field === field) setFieldError(null);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;

    const form = event.currentTarget;
    const emailInput = form.elements.namedItem("email") as HTMLInputElement;
    const address = emailInput.value.trim();
    setMessage(null);

    function showFieldError(field: Field, text: string) {
      setFieldError({ field, text });
      requestAnimationFrame(() => {
        (form.elements.namedItem(field) as HTMLInputElement | null)?.focus();
      });
    }

    const values = new FormData(form);
    const firstName = String(values.get("first_name") ?? "").trim();
    const lastName = String(values.get("last_name") ?? "").trim();
    if (!signingIn && !firstName) {
      showFieldError("first_name", "Escribe tu nombre.");
      return;
    }
    if (!signingIn && !lastName) {
      showFieldError("last_name", "Escribe tu apellido.");
      return;
    }
    if (!address || emailInput.validity.typeMismatch) {
      showFieldError("email", "Escribe un correo electrónico válido, como nombre@ejemplo.com.");
      return;
    }
    if (password.length < MIN_PASSWORD_LENGTH) {
      showFieldError("password", `Escribe una contraseña de al menos ${MIN_PASSWORD_LENGTH} caracteres.`);
      return;
    }
    if (!signingIn && confirmation !== password) {
      showFieldError("confirmation", "Las contraseñas deben coincidir.");
      return;
    }

    setFieldError(null);
    setPending("credentials");
    try {
      const credentials = { email: address, password };
      const { error, data } = signingIn
        ? await supabase.auth.signInWithPassword(credentials)
        : await supabase.auth.signUp({
          ...credentials,
          options: { data: { first_name: firstName, last_name: lastName, full_name: `${firstName} ${lastName}` } },
        });
      if (error?.code === "weak_password") {
        showFieldError("password", authErrors.weak_password);
      } else if (error?.code === "user_already_exists" || error?.code === "email_exists") {
        showFieldError("email", authErrors.user_already_exists);
      } else if (error?.code === "invalid_credentials") {
        showFieldError("email", authErrors.invalid_credentials);
      } else if (error) {
        throw error;
      } else if (!signingIn && !data.session) {
        setMessage({ text: "Revisa tu correo para confirmar la cuenta." });
      }
    } catch (error) {
      const fallback = signingIn
        ? "No pudimos iniciar sesión. Inténtalo de nuevo."
        : "No pudimos crear tu cuenta. Inténtalo de nuevo.";
      setMessage({ text: friendlyAuthError(error, fallback), error: true });
    } finally {
      setPending(null);
    }
  }

  async function continueWithProvider(provider: (typeof providers)[number]) {
    if (busy) return;
    setPending(provider.id);
    setFieldError(null);
    setMessage(null);
    try {
      const { error } = await supabase.auth.signInWithOAuth({
        provider: provider.id,
        options: { redirectTo: new URL("/", window.location.origin).href, scopes: provider.scopes },
      });
      if (error) throw error;
    } catch (error) {
      setMessage({
        text: friendlyAuthError(error, `No pudimos conectar con ${provider.label}. Inténtalo de nuevo.`),
        error: true,
      });
    } finally {
      setPending(null);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="campus-auth" data-mode={mode} aria-labelledby="auth-title">
      <div>
        <h2 id="auth-title" tabIndex={-1}>{signingIn ? "Inicia sesión" : "Crea tu cuenta"}</h2>
        {signingIn && <p className="mt-2 text-sm">Usa tu correo y contraseña para continuar.</p>}
      </div>
      {!signingIn && (
        <div className="grid grid-cols-2 gap-3">
          {nameFields.map(({ name, label, autoComplete, placeholder }) => {
            const id = `auth-${name}`;
            const error = errorFor(name);
            return (
              <div className="campus-field content-start" key={name}>
                <label htmlFor={id} className="campus-label">{label}</label>
                <input
                  id={id}
                  name={name}
                  autoComplete={autoComplete}
                  placeholder={placeholder}
                  aria-describedby={error ? `${id}-error` : undefined}
                  aria-invalid={error ? true : undefined}
                  required
                  onChange={() => clearFieldError(name)}
                  className="campus-control"
                />
                {error && <p id={`${id}-error`} className="campus-auth-field-error" role="alert">{error}</p>}
              </div>
            );
          })}
        </div>
      )}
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
            aria-describedby={[!signingIn && "auth-email-help", errorFor("email") && "auth-email-error"].filter(Boolean).join(" ") || undefined}
            aria-invalid={errorFor("email") ? true : undefined}
            required
            value={email}
            onChange={(event) => {
              setEmail(event.target.value);
              clearFieldError("email");
            }}
            className="campus-control"
          />
        </div>
        {!signingIn && <p id="auth-email-help" className="campus-subtle">Usa tu correo institucional.</p>}
        {errorFor("email") && <p id="auth-email-error" className="campus-auth-field-error" role="alert">{errorFor("email")}</p>}
      </div>
      <PasswordField
        key={mode}
        name="password"
        label="Contraseña"
        autoComplete={signingIn ? "current-password" : "new-password"}
        placeholder={signingIn ? "••••••••" : "Elige una contraseña"}
        value={password}
        onChange={(value) => {
          setPassword(value);
          clearFieldError("password");
        }}
        error={errorFor("password")}
        showLength
      />
      {!signingIn && (
        <PasswordField
          name="confirmation"
          label="Confirmar contraseña"
          autoComplete="new-password"
          placeholder="Repite tu contraseña"
          value={confirmation}
          onChange={(value) => {
            setConfirmation(value);
            clearFieldError("confirmation");
          }}
          error={errorFor("confirmation")}
        />
      )}
      <div className="sr-only" role="status">{busy ? "Procesando la solicitud…" : ""}</div>
      {message && (
        <p role={message.error ? "alert" : "status"} className={`campus-notice campus-notice-${message.error ? "error" : "info"}`}>
          {message.text}
        </p>
      )}
      <button type="submit" disabled={busy} className="campus-button">
        {signingIn
          ? (pending === "credentials" ? "Iniciando sesión…" : "Iniciar sesión")
          : (pending === "credentials" ? "Creando cuenta…" : "Crear cuenta")}
      </button>
      <div className="campus-auth-social">
        <p className="campus-auth-divider">{signingIn ? "o inicia sesión con" : "o regístrate con"}</p>
        <div className="campus-auth-providers">
          {providers.map((provider) => (
            <button
              key={provider.id}
              type="button"
              className="campus-button campus-button-secondary"
              aria-label={`${signingIn ? "Iniciar sesión" : "Registrarse"} con ${provider.label}`}
              disabled={busy}
              onClick={() => void continueWithProvider(provider)}
            >
              <ProviderLogo provider={provider.id} />
              {pending === provider.id ? "Conectando…" : provider.label}
            </button>
          ))}
        </div>
      </div>
      <p className="campus-auth-switch">
        {signingIn ? "¿No tienes cuenta?" : "¿Ya tienes cuenta?"}{" "}
        <button
          type="button"
          disabled={busy}
          onClick={(event) => {
            const title = event.currentTarget.form?.querySelector<HTMLElement>("#auth-title");
            setMode(signingIn ? "signup" : "login");
            setPassword("");
            setConfirmation("");
            setFieldError(null);
            setMessage(null);
            requestAnimationFrame(() => title?.focus());
          }}
        >
          {signingIn ? "Regístrate" : "Inicia sesión"}
        </button>
      </p>
    </form>
  );
}
