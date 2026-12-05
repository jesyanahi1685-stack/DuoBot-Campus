"use client";

import { useLayoutEffect, useRef, type ReactNode } from "react";
import { gsap } from "gsap";
import "./StaggeredMenu.css";

type Props = {
  children: ReactNode;
  account: ReactNode;
  open: boolean;
  onClose: () => void;
};

export default function StaggeredMenu({ children, account, open, onClose }: Props) {
  const root = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    if (!open) return;

    const motion = gsap.matchMedia(root);
    motion.add("(prefers-reduced-motion: no-preference)", () => {
      gsap.timeline()
        .from(".campus-menu-layer", { xPercent: -100, duration: 0.32, stagger: 0.05, ease: "power3.out" })
        .from(".campus-menu-panel", { xPercent: -100, duration: 0.36, ease: "power3.out" }, 0.1)
        .from(".campus-menu-section", { y: 8, opacity: 0, duration: 0.24, stagger: 0.06 }, 0.22);
    });

    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !event.defaultPrevented && !event.isComposing) onClose();
    };
    window.addEventListener("keydown", handleEscape);
    return () => {
      motion.revert();
      window.removeEventListener("keydown", handleEscape);
    };
  }, [open, onClose]);

  return (
    <>
      {open && <div className="campus-menu-backdrop" aria-hidden="true" onClick={onClose} />}
      <div className="campus-menu-slot" ref={root} inert={!open} aria-hidden={!open}>
        <div className="campus-menu-layer" aria-hidden="true" />
        <div className="campus-menu-layer campus-menu-layer-accent" aria-hidden="true" />
        <aside id="campus-chat-menu" className="campus-menu-panel" aria-label="Menú del chat">
          <div className="campus-menu-scroll">
            <div className="campus-menu-section campus-menu-actions">
              <div id="campus-new-conversation-slot" />
              {children}
            </div>
            <section className="campus-menu-section campus-menu-history" aria-labelledby="campus-history-title">
              <h2 id="campus-history-title">Conversaciones</h2>
              <div id="a3-history-slot" />
            </section>
          </div>
          <div className="campus-menu-section campus-menu-footer">
            {account}
          </div>
        </aside>
      </div>
    </>
  );
}
