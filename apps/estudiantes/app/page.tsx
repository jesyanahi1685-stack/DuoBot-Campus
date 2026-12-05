"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Image from "next/image";
import type { Session } from "@supabase/supabase-js";
import AuthForm from "@/components/AuthForm";
import ArtifactsPanel from "@/components/ArtifactsPanel";
import Billing from "@/components/Billing";
import Chat from "@/components/Chat";
import LoginBackdrop from "@/components/LoginBackdrop";
import Logo from "@/components/Logo";
import SettingsDialog from "@/components/SettingsDialog";
import SidebarAccount from "@/components/SidebarAccount";
import StaggeredMenu from "@/components/StaggeredMenu";
import SwipeToast from "@/components/SwipeToast";
import { API_URL, APP } from "@/lib/config";
import type { QuotaDisplay } from "@/lib/history";
import { getSupabase } from "@/lib/supabase";
import loginIllustration from "./login-illustration.png";

type Me = { email: string; role: string; plan: string };

export default function Home() {
  const supabase = getSupabase();
  const [session, setSession] = useState<Session | null>(null);
  const [ready, setReady] = useState(false);
  const [me, setMe] = useState<Me | null>(null);
  const [sessionExpired, setSessionExpired] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [artifactsOpen, setArtifactsOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [quota, setQuota] = useState<QuotaDisplay | null>(null);
  const menuButton = useRef<HTMLButtonElement>(null);
  const [notice, setNotice] = useState<{ text: string; tone: "info" | "warning" } | null>(null);
  const [showPremiumToast, setShowPremiumToast] = useState(false);

  useEffect(() => {
    if (!supabase) return setReady(true);
    supabase.auth.getSession().then(({ data }) => {
      setSession(data.session);
      setReady(true);
    });
    const { data } = supabase.auth.onAuthStateChange((event, s) => {
      if (event === "SIGNED_IN") setSessionExpired(false);
      if (event === "SIGNED_OUT") {
        setMenuOpen(false);
        setShowPremiumToast(false);
        setArtifactsOpen(false);
        setSettingsOpen(false);
        setQuota(null);
      }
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

    (async () => {
      let current = await fetchMe(token);
      if (cancelled) return;
      setMe(current);
      if (checkout === "cancel") {
        window.history.replaceState({}, "", window.location.pathname);
        return setNotice({ text: "El pago se canceló. No se hizo ningún cargo.", tone: "info" });
      }
      if (checkout !== "success") return;
      // El plan cambia cuando Stripe avisa por webhook: puede tardar unos segundos.
      setNotice({ text: "Pago recibido. Actualizando tu plan…", tone: "info" });
      for (let i = 0; i < 8 && current?.plan !== "premium"; i++) {
        await new Promise((resolve) => setTimeout(resolve, 2000));
        if (cancelled) return;
        current = await fetchMe(token);
        if (cancelled) return;
        setMe(current);
      }
      window.history.replaceState({}, "", window.location.pathname);
      if (current?.plan === "premium") {
        setNotice(null);
        setShowPremiumToast(true);
      } else {
        setNotice({ text: "El pago sigue pendiente de confirmación. Recarga la página en unos minutos.", tone: "warning" });
      }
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
          {session && (
            <button
              ref={menuButton}
              type="button"
              className="campus-button campus-menu-toggle"
              aria-label="Menú del chat"
              aria-expanded={menuOpen}
              aria-controls="campus-chat-menu"
              onClick={() => {
                if (window.matchMedia("(max-width: 800px)").matches) setArtifactsOpen(false);
                setMenuOpen((open) => !open);
              }}
            >
              <span aria-hidden="true" className="campus-menu-icon" />
            </button>
          )}
          <div className="campus-brand">
            <Logo size={32} className="campus-mark" aria-hidden="true" />
            <span className="campus-wordmark">DuoBot Campus</span>
            <span className="campus-area">Estudiantes</span>
          </div>
          {session && (
            <button
              type="button"
              className="campus-button campus-menu-toggle campus-artifacts-toggle"
              aria-label="Panel de artefactos"
              aria-expanded={artifactsOpen}
              aria-controls="campus-artifacts"
              onClick={() => {
                if (window.matchMedia("(max-width: 800px)").matches) setMenuOpen(false);
                setArtifactsOpen((open) => !open);
              }}
            >
              <span aria-hidden="true" className="campus-menu-icon" />
            </button>
          )}
        </div>
      </header>

      <main className={session ? "campus-main campus-main-signed" : "campus-main campus-main-login"}>
        {!ready || !supabase || !session ? (
          <div className="campus-login">
            <section className="campus-intro" aria-labelledby="campus-intro-title">
              <h1 id="campus-intro-title">Entiende el <span>desempeño</span> estudiantil.</h1>
              <p>Consulta el desempeño estudiantil y pide que te expliquemos los resultados.</p>
              <div className="campus-intro-illustration">
                <Image
                  src={loginIllustration}
                  alt=""
                  sizes="(max-width: 460px) calc(100vw - 56px), (max-width: 767px) 422px, (max-width: 992px) 48vw, 460px"
                  priority
                />
              </div>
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
            <StaggeredMenu
              open={menuOpen}
              onClose={closeMenu}
              account={menuOpen && (
                <SidebarAccount
                  user={session.user}
                  email={me?.email}
                  role={me?.role}
                  plan={me?.plan}
                  token={session.access_token}
                  onSignOut={signOut}
                  onSettings={() => setSettingsOpen(true)}
                />
              )}
            >
              <Billing key={session.user.id} token={session.access_token} plan={me?.plan} />
            </StaggeredMenu>
            <div
              className="campus-conversation"
              onFocus={(event) => {
                if (event.currentTarget.contains(event.target) && window.matchMedia("(max-width: 800px)").matches) {
                  setMenuOpen(false);
                  setArtifactsOpen(false);
                }
              }}
            >
              {notice && (
                <div className="campus-checkout-feedback">
                  <p className={`campus-notice campus-notice-${notice.tone}`} role="status">{notice.text}</p>
                </div>
              )}
              <Chat
                key={session.user.id}
                token={session.access_token}
                onUnauthorized={handleExpiredSession}
                plan={me?.plan}
                onUpgrade={() => {
                  if (window.matchMedia("(max-width: 800px)").matches) setArtifactsOpen(false);
                  setMenuOpen(true);
                }}
                onHistorySelected={closeMenu}
                quota={quota}
                onQuotaChange={setQuota}
              />
            </div>
            {showPremiumToast && <SwipeToast title="Tu plan Premium está activo." duration={30_000} />}
            {artifactsOpen && (
              <div className="campus-menu-backdrop" aria-hidden="true" onClick={() => setArtifactsOpen(false)} />
            )}
            <ArtifactsPanel open={artifactsOpen} />
            {settingsOpen && <SettingsDialog quota={quota} onClose={() => setSettingsOpen(false)} />}
          </div>
        )}
      </main>
    </div>
  );
}
