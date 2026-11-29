"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { Session } from "@supabase/supabase-js";
import AuthForm from "@/components/AuthForm";
import Billing from "@/components/Billing";
import Chat from "@/components/Chat";
import LoginBackdrop from "@/components/LoginBackdrop";
import Logo from "@/components/Logo";
import StaggeredMenu from "@/components/StaggeredMenu";
import { API_URL, APP } from "@/lib/config";
import { getSupabase } from "@/lib/supabase";

type Me = { email: string; role: string; plan: string };

export default function Home() {
  const supabase = getSupabase();
  const [session, setSession] = useState<Session | null>(null);
  const [ready, setReady] = useState(false);
  const [me, setMe] = useState<Me | null>(null);
  const [sessionExpired, setSessionExpired] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const menuButton = useRef<HTMLButtonElement>(null);
  const [notice, setNotice] = useState<{ text: string; tone: "info" | "warning" | "success" } | null>(null);

  useEffect(() => {
    if (!supabase) return setReady(true);
    supabase.auth.getSession().then(({ data }) => {
      setSession(data.session);
      setReady(true);
    });
    const { data } = supabase.auth.onAuthStateChange((event, s) => {
      if (event === "SIGNED_IN") setSessionExpired(false);
      if (event === "SIGNED_OUT") setMenuOpen(false);
      setSession(s);
    });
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
      setNotice({ text: "Pago recibido. Actualizando tu plan…", tone: "info" });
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
  const closeMenu = useCallback(() => {
    setMenuOpen(false);
    menuButton.current?.focus();
  }, []);
  const handleExpiredSession = () => {
    setSessionExpired(true);
    return signOut();
  };

  return (
    <div className={session ? "campus-shell campus-shell-chat" : "campus-shell campus-shell-login"} data-area={APP.key}>
      {!session && <LoginBackdrop />}
      <header className="campus-header">
        <div className="campus-header-inner">
          <div className="campus-brand">
            {session && (
              <button
                ref={menuButton}
                type="button"
                className="campus-button campus-menu-toggle"
                aria-label="Menú del chat"
                aria-expanded={menuOpen}
                aria-controls="campus-chat-menu"
                onClick={() => setMenuOpen((open) => !open)}
              >
                <span aria-hidden="true" className="campus-menu-icon" />
              </button>
            )}
            <Logo size={32} className="campus-mark" aria-hidden="true" />
            <span className="campus-wordmark">DuoBot Campus</span>
            <span className="campus-area">Estudiantes</span>
          </div>
          {session && (
            <div className="campus-account">
              <p>{me?.email ?? session.user.email}{me && <> · Rol: {me.role}</>}</p>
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
              <h1 id="campus-intro-title">Entiende el desempeño estudiantil.</h1>
              <p>Consulta el desempeño estudiantil y pide que te expliquemos los resultados.</p>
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
                  {sessionExpired && (
                    <p className="campus-notice campus-notice-warning mb-4" role="alert">
                      Tu sesión ya no es válida. Inicia sesión de nuevo para continuar.
                    </p>
                  )}
                  <AuthForm supabase={supabase} />
                </>
              )}
            </div>
          </div>
        ) : (
          <div className="campus-workspace" data-menu-open={menuOpen}>
            <StaggeredMenu open={menuOpen} onClose={closeMenu}>
              {me && <Billing key={session.user.id} token={session.access_token} plan={me.plan} />}
            </StaggeredMenu>
            <div
              className="campus-conversation"
              onFocus={() => {
                if (menuOpen && window.matchMedia("(max-width: 800px)").matches) setMenuOpen(false);
              }}
            >
              {notice && (
                <div className="campus-checkout-feedback">
                  <p className={`campus-notice campus-notice-${notice.tone}`} role="status">{notice.text}</p>
                </div>
              )}
              <Chat key={session.user.id} token={session.access_token} onUnauthorized={handleExpiredSession} />
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
