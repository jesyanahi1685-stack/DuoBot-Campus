"use client";

import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import ArrowUp01Icon from "@hugeicons/core-free-icons/ArrowUp01Icon";
import Attachment01Icon from "@hugeicons/core-free-icons/Attachment01Icon";
import Calendar03Icon from "@hugeicons/core-free-icons/Calendar03Icon";
import ChartLineData01Icon from "@hugeicons/core-free-icons/ChartLineData01Icon";
import File02Icon from "@hugeicons/core-free-icons/File02Icon";
import Globe02Icon from "@hugeicons/core-free-icons/Globe02Icon";
import Mail01Icon from "@hugeicons/core-free-icons/Mail01Icon";
import Mic01Icon from "@hugeicons/core-free-icons/Mic01Icon";
import PlusSignIcon from "@hugeicons/core-free-icons/PlusSignIcon";
import { HugeiconsIcon } from "@hugeicons/react";
import { motion, useReducedMotion } from "motion/react";
import "./PromptBar.css";

const sources = [
  { name: "Fotos y archivos", icon: Attachment01Icon },
  { name: "Buscar en la web", icon: Globe02Icon },
  { name: "Datos estudiantiles", icon: ChartLineData01Icon },
  { name: "Documentos", icon: File02Icon },
  { name: "Correo", icon: Mail01Icon },
  { name: "Calendario", icon: Calendar03Icon },
];

export default function PromptBar({ children, canSend, busy }: {
  children: ReactNode;
  canSend: boolean;
  busy: boolean;
}) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const plus = useRef<HTMLButtonElement>(null);
  const id = useId();
  const reduceMotion = useReducedMotion();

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
      className="campus-composer-box prompt-bar"
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
      }}
      onChange={() => setOpen(false)}
      onKeyDown={(event) => {
        if (event.key !== "Escape" || !open || event.nativeEvent.isComposing) return;
        event.preventDefault();
        setOpen(false);
        plus.current?.focus();
      }}
    >
      {children}
      <div className="prompt-bar-tools">
        <div className="prompt-bar-sources">
          <button
            ref={plus}
            className="prompt-bar-tool"
            type="button"
            aria-label="Opciones del chat"
            aria-controls={open ? id : undefined}
            aria-expanded={open}
            onClick={() => setOpen((value) => !value)}
          >
            <HugeiconsIcon icon={PlusSignIcon} size={19} aria-hidden="true" />
          </button>
          {open && (
            <motion.div
              id={id}
              className="campus-popover prompt-bar-popover"
              initial={reduceMotion ? false : { opacity: 0, y: 5, scale: 0.98 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              transition={{ duration: reduceMotion ? 0 : 0.18 }}
            >
              <p>Próximamente</p>
              <ul>
                {sources.map(({ name, icon }) => (
                  <li key={name}><HugeiconsIcon icon={icon} size={17} aria-hidden="true" />{name}</li>
                ))}
              </ul>
            </motion.div>
          )}
        </div>
        <button type="button" className="prompt-bar-tool prompt-bar-mic" disabled aria-label="Dictado por voz (próximamente)" title="Dictado por voz próximamente">
          <HugeiconsIcon icon={Mic01Icon} size={19} aria-hidden="true" />
        </button>
        <button type="submit" className="campus-button campus-send" disabled={busy || !canSend} aria-label="Enviar">
          <HugeiconsIcon icon={ArrowUp01Icon} size={21} strokeWidth={2.25} aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}
