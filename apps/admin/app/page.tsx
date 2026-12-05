"use client";

import { useCallback, useEffect, useState } from "react";
import type { Session } from "@supabase/supabase-js";
import AuthForm from "@/components/AuthForm";
import Billing from "@/components/Billing";
import Chat from "@/components/Chat";
import LoginBackdrop from "@/components/LoginBackdrop";
import Logo from "@/components/Logo";
import { API_URL, APP } from "@/lib/config";
import { getSupabase } from "@/lib/supabase";

type Me = { email: string; role: string; plan: string };

export default function Home() {
  const supabase = getSupabase();
  const [session, setSession] = useState<Session | null>(null);
  const [ready, setReady] = useState(false);
  const [me, setMe] = useState<Me | null>(null);
  const [sessionNotice, setSessionNotice] = useState(false);
  const [notice, setNotice] = useState<{ text: string; tone: "info" | "warning" | "success" } | null>(null);

  useEffect(() => {
    if (!supabase) return setReady(true);
    supabase.auth.getSession().then(({ data }) => {
      setSession(data.session);
      setReady(true);
    });
    const { data } = supabase.auth.onAuthStateChange((_event, s) => setSession(s));
    return () => data.subscription.unsubscribe();
  }, [supabase]);

  const fetchMe = useCallback(async (token: string): Promise<Me | null> => {
    try {
      const r = await fetch(`${API_URL}/me`, { headers: { Authorization: `Bearer ${token}` } });
      return r.ok ? await r.json() : null;
    } catch {
      return null;
    }
  }, []);

  useEffect(() => {
    if (!session) return setMe(null);
    setSessionNotice(false);
    let cancelled = false;
    const token = session.access_token;
    const checkout = new URLSearchParams(window.location.search).get("checkout");
    if (checkout) window.history.replaceState({}, "", window.location.pathname);

    (async () => {
      let current = await fetchMe(token);
      if (cancelled) return;
      setMe(current);
      if (checkout === "cancel") return setNotice({ text: "El pago se canceló. No se hizo ningún cargo.", tone: "info" });
      if (checkout !== "success") return;
      // El plan cambia cuando Stripe avisa por webhook: puede tardar unos segundos.
      setNotice({ text: "Regresaste de Checkout. Verificando la confirmación de tu plan…", tone: "info" });
      for (let i = 0; i < 8 && current?.plan !== "premium"; i++) {
        await new Promise((resolve) => setTimeout(resolve, 2000));
        if (cancelled) return;
        current = await fetchMe(token);
        setMe(current);
      }
      setNotice(
        current?.plan === "premium"
          ? { text: "Tu plan Premium está activo.", tone: "success" }
          : { text: "El pago sigue pendiente de confirmación. Recarga la página en unos minutos.", tone: "warning" }
      );
    })();
    return () => {
      cancelled = true;
    };
  }, [session, fetchMe]);

  const signOut = () => supabase?.auth.signOut();
  const expiredSession = () => {
    setSessionNotice(true);
    return signOut();
  };

  return (
    <div className={session ? "campus-shell campus-shell-chat" : "campus-shell campus-shell-login"} data-area={APP.key}>
      {!session && <LoginBackdrop />}
      <header className="campus-header">
        <div className="campus-header-inner">
          <div className="campus-brand">
            <Logo size={32} className="campus-mark" aria-hidden="true" />
            <span className="campus-wordmark">DuoBot Campus</span>
            <span className="campus-area">Administrativo</span>
          </div>
          {session && (
            <div className="campus-account">
              <div className="admin-profile">
                <span className="admin-avatar" aria-hidden="true">{(me?.email ?? session.user.email ?? "?").charAt(0).toUpperCase()}</span>
                <div className="admin-profile-detail"><p>{me?.email ?? session.user.email}</p><span className="admin-role">{me ? `Rol: ${me.role}` : "Perfil sin confirmar"}</span></div>
              </div>
              <button type="button" onClick={signOut} className="campus-button campus-button-text">
                Cerrar sesión
              </button>
            </div>
          )}
        </div>
      </header>

      <main className={session ? "campus-main campus-main-signed" : "campus-main campus-main-login"}>
        {!ready || !supabase || !session ? (
          <div className="campus-login">
            <section className="campus-intro" aria-labelledby="campus-intro-title">
              <span className="admin-eyebrow">Portal de gestión del campus</span>
              <h1 id="campus-intro-title">Información para la gestión administrativa.</h1>
              <p>Consulta la operación del campus mediante el asistente DuoBot, con acceso según los permisos de tu cuenta.</p>
              <ul className="admin-intro-list"><li>Indicadores de matrícula y nuevos ingresos</li><li>Presupuesto y gasto por carrera y periodo</li><li>Consulta de perfil y suscripción</li></ul>
            </section>
            <div className="campus-login-form">
              {!ready ? (
                <p className="campus-subtle" role="status">Comprobando tu sesión…</p>
              ) : !supabase ? (
                <p className="campus-notice campus-notice-warning" role="status">
                  El acceso no está disponible. Falta configurar NEXT_PUBLIC_SUPABASE_URL y NEXT_PUBLIC_SUPABASE_ANON_KEY (ver .env.example).
                </p>
              ) : (
                <>
                  {sessionNotice && <p className="campus-notice campus-notice-warning" role="alert">Tu sesión ya no es válida. Inicia sesión de nuevo para continuar.</p>}
                  <AuthForm supabase={supabase} />
                </>
              )}
            </div>
          </div>
        ) : (
          <div className="campus-workspace">
            <Chat key={session.user.id} token={session.access_token} onUnauthorized={expiredSession} plan={me?.plan} onUpgrade={() => document.getElementById("a3-billing-action")?.focus()} />
            {me ? <Billing token={session.access_token} plan={me.plan} notice={notice} /> : (
              <div className="campus-plan"><p role="status">Perfil y plan aún sin confirmar. Si persiste, comprueba la conexión y recarga.</p></div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
