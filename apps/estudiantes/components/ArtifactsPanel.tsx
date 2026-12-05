"use client";

import { useRef, useState } from "react";

const MIN_WIDTH = 224;

export default function ArtifactsPanel({ open }: { open: boolean }) {
  const panel = useRef<HTMLElement>(null);
  const drag = useRef<{ x: number; width: number } | null>(null);
  const [requestedWidth, setRequestedWidth] = useState(320);

  function maxWidth() {
    const workspace = panel.current?.parentElement;
    const width = workspace?.clientWidth ?? MIN_WIDTH;
    if (window.matchMedia("(max-width: 800px)").matches) return Math.max(MIN_WIDTH, width - 24);
    const available = workspace?.dataset.menuOpen === "true" ? width - 560 : width - 288;
    return Math.max(MIN_WIDTH, Math.min(Math.floor(width * 0.55), available));
  }

  function resize(width: number) {
    setRequestedWidth(Math.min(maxWidth(), Math.max(MIN_WIDTH, width)));
  }

  return (
    <aside
      ref={panel}
      id="campus-artifacts"
      className="campus-artifacts"
      aria-labelledby="campus-artifacts-title"
      hidden={!open}
      style={{ width: requestedWidth }}
    >
      <div
        className="campus-artifacts-resize"
        role="separator"
        aria-label="Ancho del panel de artefactos"
        aria-orientation="vertical"
        aria-controls="campus-artifacts"
        tabIndex={0}
        onPointerDown={(event) => {
          if (event.button !== 0 || !panel.current) return;
          event.currentTarget.focus();
          event.currentTarget.setPointerCapture(event.pointerId);
          drag.current = { x: event.clientX, width: panel.current.offsetWidth };
        }}
        onPointerMove={(event) => {
          if (drag.current) resize(drag.current.width + drag.current.x - event.clientX);
        }}
        onLostPointerCapture={() => { drag.current = null; }}
        onKeyDown={(event) => {
          const width = panel.current?.offsetWidth ?? requestedWidth;
          switch (event.key) {
            case "ArrowLeft": resize(width + 24); break;
            case "ArrowRight": resize(width - 24); break;
            case "Home": resize(MIN_WIDTH); break;
            case "End": resize(maxWidth()); break;
            default: return;
          }
          event.preventDefault();
        }}
      />
      <div className="campus-artifacts-content">
        <h2 id="campus-artifacts-title">Artefactos</h2>
        <p>Los documentos que generes aparecerán aquí.</p>
      </div>
    </aside>
  );
}
