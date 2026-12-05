"use client";

import { useEffect, useId, useRef } from "react";
import { Cancel01Icon, DashboardSpeed01Icon } from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";
import type { QuotaDisplay } from "@/lib/history";
import "./SettingsDialog.css";

export default function SettingsDialog({ onClose, quota }: { onClose: () => void; quota: QuotaDisplay | null }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const id = useId();

  useEffect(() => {
    const element = dialog.current;
    if (!element) return;
    element.showModal();
    return () => element.close();
  }, []);

  return (
    <dialog
      ref={dialog}
      className="campus-settings"
      aria-labelledby={`${id}-title`}
      onCancel={(event) => {
        event.preventDefault();
        event.stopPropagation();
        onClose();
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
      onKeyDown={(event) => {
        if (event.key === "Escape") event.stopPropagation();
      }}
    >
      <header className="campus-settings-header">
        <h2 id={`${id}-title`}>Configuración</h2>
        <button type="button" autoFocus onClick={onClose} aria-label="Cerrar configuración">
          <HugeiconsIcon icon={Cancel01Icon} size={19} aria-hidden="true" />
        </button>
      </header>
      <div className="campus-settings-body">
        <nav className="campus-settings-nav" aria-label="Secciones de configuración">
          <span aria-current="page">
            <HugeiconsIcon icon={DashboardSpeed01Icon} size={17} aria-hidden="true" />
            Cuota
          </span>
        </nav>
        <section className="campus-settings-quota" aria-labelledby={`${id}-quota`}>
          <h3 id={`${id}-quota`}>Cuota de mensajes</h3>
          {quota ? (
            <>
              <p className="campus-settings-balance">
                <strong>{quota.remaining}</strong> de {quota.limit} mensajes disponibles hoy
              </p>
              {quota.limit > 0 && (
                <meter
                  className="campus-settings-meter"
                  min={0}
                  max={quota.limit}
                  value={quota.remaining}
                  aria-label="Mensajes disponibles hoy"
                  aria-valuetext={`${quota.remaining} de ${quota.limit}`}
                />
              )}
            </>
          ) : (
            <p className="campus-settings-balance">Tu cuota diaria aparecerá después de una consulta.</p>
          )}
        </section>
      </div>
    </dialog>
  );
}
