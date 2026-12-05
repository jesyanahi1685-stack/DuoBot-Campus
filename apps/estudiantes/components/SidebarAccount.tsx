"use client";

import { useEffect, useId, useRef, useState } from "react";
import type { User } from "@supabase/supabase-js";
import { motion, useReducedMotion } from "motion/react";
import { Globe02Icon, HelpCircleIcon, Logout01Icon, Settings01Icon } from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";
import Billing from "./Billing";

type Props = {
  user: User;
  email?: string;
  role?: string;
  plan?: string;
  token: string;
  onSignOut: () => void;
  onSettings: () => void;
};

const futureOptions = [
  { label: "Idioma", icon: Globe02Icon },
  { label: "Ayuda", icon: HelpCircleIcon },
];

export default function SidebarAccount({ user, email, role, plan, token, onSignOut, onSettings }: Props) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const id = useId();
  const reduceMotion = useReducedMotion();
  const name = [user.user_metadata.full_name, user.user_metadata.name]
    .find((value): value is string => typeof value === "string" && Boolean(value.trim()))?.trim();
  const label = name || email || user.email || "Cuenta";
  const initial = Array.from(label)[0].toLocaleUpperCase("es");

  useEffect(() => {
    if (!open) return;
    const dismiss = (event: PointerEvent) => {
      if (event.target instanceof Node && !root.current?.contains(event.target)) setOpen(false);
    };
    document.addEventListener("pointerdown", dismiss);
    return () => document.removeEventListener("pointerdown", dismiss);
  }, [open]);

  return (
    <div
      ref={root}
      className="campus-sidebar-account"
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
      }}
      onKeyDown={(event) => {
        if (event.key !== "Escape" || !open || event.nativeEvent.isComposing) return;
        event.preventDefault();
        setOpen(false);
        trigger.current?.focus();
      }}
    >
      <button
        ref={trigger}
        type="button"
        className="campus-account-trigger"
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        title={label}
        onClick={() => setOpen((value) => !value)}
      >
        <span className="campus-account-avatar" aria-hidden="true">{initial}</span>
        <span className="campus-account-identity">
          <span className="campus-account-name">{label}</span>
          {(plan || role) && <span className="campus-account-role">{plan === "premium" ? "Premium" : plan ? "Gratuito" : role}</span>}
        </span>
        <span className="campus-account-chevron" aria-hidden="true" />
      </button>
      {open && (
        <motion.div
          id={id}
          className="campus-popover campus-account-popover"
          initial={reduceMotion ? false : { opacity: 0, y: 5, scale: 0.98 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          transition={{ duration: reduceMotion ? 0 : 0.18 }}
        >
          <button
            type="button"
            className="campus-menu-row"
            onClick={() => {
              trigger.current?.focus();
              setOpen(false);
              onSettings();
            }}
          >
            <HugeiconsIcon icon={Settings01Icon} size={18} aria-hidden="true" />
            Configuración
          </button>
          {futureOptions.map(({ label, icon }) => (
            <button key={label} type="button" className="campus-menu-row" disabled>
              <HugeiconsIcon icon={icon} size={18} aria-hidden="true" />
              {label}
            </button>
          ))}
          <hr />
          <Billing token={token} plan={plan} inAccount />
          <hr />
          <button type="button" className="campus-menu-row" onClick={onSignOut}>
            <HugeiconsIcon icon={Logout01Icon} size={18} aria-hidden="true" />
            Cerrar sesión
          </button>
        </motion.div>
      )}
    </div>
  );
}
