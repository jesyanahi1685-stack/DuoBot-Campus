"use client";

import { useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent } from "react";
import { gsap } from "gsap";
import { Cancel01Icon, Download01Icon } from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";
import { downloadChatAttachment, type ChatAttachment } from "@/lib/history";
import { ArtifactPreview, attachmentFormat, OfficeIcon } from "./ChatArtifact";

const MIN_WIDTH = 224;

function artifactLabels(artifacts: Artifact[]) {
  const idsByFilename = new Map<string, number[]>();
  for (const { id, attachment } of artifacts) {
    const filename = attachment.filename;
    const ids = idsByFilename.get(filename) ?? [];
    ids.push(id);
    idsByFilename.set(filename, ids);
  }

  const labels = new Map<number, string>();
  for (const [filename, ids] of idsByFilename) {
    ids.forEach((id, index) => {
      labels.set(id, ids.length === 1 ? filename : filename + " · " + (index + 1));
    });
  }
  return labels;
}

type Artifact = { id: number; attachment: ChatAttachment };

type ArtifactsPanelProps = {
  open: boolean;
  artifacts: Artifact[];
  tabs: number[];
  activeId: number | null;
  onSelect: (id: number) => void;
  onCloseTab: (id: number) => void;
  onClosePanel: () => void;
};

export default function ArtifactsPanel({ open, artifacts, tabs, activeId, onSelect, onCloseTab, onClosePanel }: ArtifactsPanelProps) {
  const panel = useRef<HTMLElement>(null);
  const drag = useRef<{ x: number; width: number } | null>(null);
  const [requestedWidth, setRequestedWidth] = useState<number>();
  const tabButtons = useRef(new Map<number, HTMLButtonElement>());
  const closePanel = useRef<HTMLButtonElement>(null);
  const files = new Map(artifacts.map((artifact) => [artifact.id, artifact]));
  const labels = artifactLabels(artifacts);
  const visibleTabs = tabs.flatMap((id) => {
    const file = files.get(id);
    return file ? [file] : [];
  });
  const active = activeId === null ? undefined : files.get(activeId);

  useEffect(() => {
    if (open && activeId !== null) {
      tabButtons.current.get(activeId)?.parentElement?.scrollIntoView({ block: "nearest", inline: "nearest" });
    }
  }, [open, activeId]);

  useLayoutEffect(() => {
    if (!open || !panel.current) return;
    const motion = gsap.matchMedia(panel);
    motion.add("(prefers-reduced-motion: no-preference)", () => {
      gsap.timeline()
        .from(".campus-artifacts-layer", { xPercent: 100, duration: 0.32, stagger: 0.05, ease: "power3.out" })
        .from(".campus-artifacts-surface", { xPercent: 100, duration: 0.36, ease: "power3.out" }, 0.1)
        .from(".campus-artifacts-content", { y: 8, opacity: 0, duration: 0.24 }, 0.22);
    });
    return () => motion.revert();
  }, [open]);

  function maxWidth() {
    const workspace = panel.current?.parentElement;
    const width = workspace?.clientWidth ?? MIN_WIDTH;
    if (window.matchMedia("(max-width: 800px)").matches) return Math.max(MIN_WIDTH, width - 16);
    const available = workspace?.dataset.menuOpen === "true" ? width - 560 : width - 288;
    return Math.max(MIN_WIDTH, Math.min(Math.floor(width * 0.55), available));
  }

  function resize(width: number) {
    setRequestedWidth(Math.min(maxWidth(), Math.max(MIN_WIDTH, width)));
  }

  function closeTab(id: number) {
    const index = visibleTabs.findIndex((item) => item.id === id);
    const neighbor = visibleTabs[index - 1] ?? visibleTabs[index + 1];
    const focusId = activeId === id ? neighbor?.id : activeId;
    onCloseTab(id);
    requestAnimationFrame(() => {
      const target = focusId == null ? closePanel.current : tabButtons.current.get(focusId);
      target?.focus();
    });
  }

  function handleTabKey(event: KeyboardEvent<HTMLButtonElement>, id: number) {
    if (event.key === "Delete") {
      event.preventDefault();
      closeTab(id);
      return;
    }

    const index = visibleTabs.findIndex((file) => file.id === id);
    let next: Artifact;
    switch (event.key) {
      case "ArrowLeft": next = visibleTabs[(index + visibleTabs.length - 1) % visibleTabs.length]; break;
      case "ArrowRight": next = visibleTabs[(index + 1) % visibleTabs.length]; break;
      case "Home": next = visibleTabs[0]; break;
      case "End": next = visibleTabs[visibleTabs.length - 1]; break;
      default: return;
    }
    event.preventDefault();
    onSelect(next.id);
    tabButtons.current.get(next.id)?.focus();
  }

  return (
    <aside
      ref={panel}
      id="campus-artifacts"
      className="campus-artifacts"
      aria-labelledby="campus-artifacts-title"
      hidden={!open}
      style={{ width: requestedWidth }}
      onKeyDown={(event) => {
        if (event.key !== "Escape" || event.nativeEvent.isComposing) return;
        event.stopPropagation();
        onClosePanel();
      }}
    >
      <div className="campus-artifacts-layer" aria-hidden="true" />
      <div className="campus-artifacts-layer campus-artifacts-layer-accent" aria-hidden="true" />
      <div className="campus-artifacts-surface">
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
            const width = panel.current?.offsetWidth ?? MIN_WIDTH;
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
          <header className="campus-artifacts-heading">
            <h2 id="campus-artifacts-title">Artefactos</h2>
            <div className="campus-artifacts-heading-actions">
              {active && (
                <button
                  type="button"
                  className="campus-artifact-icon-button"
                  aria-label={`Descargar ${active.attachment.filename}`}
                  title="Descargar"
                  onClick={() => downloadChatAttachment(active.attachment)}
                >
                  <HugeiconsIcon icon={Download01Icon} size={20} aria-hidden="true" />
                </button>
              )}
              <button
                ref={closePanel}
                type="button"
                className="campus-artifact-icon-button"
                aria-label="Cerrar panel de artefactos"
                title="Cerrar panel"
                onClick={onClosePanel}
              >
                <HugeiconsIcon icon={Cancel01Icon} size={20} aria-hidden="true" />
              </button>
            </div>
          </header>
          {visibleTabs.length > 0 ? (
            <>
              <div role="tablist" aria-label="Archivos abiertos" className="campus-artifacts-tabs">
                {visibleTabs.map(({ id, attachment }) => {
                  const selected = id === activeId;
                  const label = labels.get(id) ?? attachment.filename;
                  return (
                    <div className="campus-artifacts-tab" key={id} data-active={selected}>
                      <button
                        ref={(node) => {
                          if (node) tabButtons.current.set(id, node);
                          else tabButtons.current.delete(id);
                        }}
                        type="button"
                        role="tab"
                        id={`artifact-tab-${id}`}
                        aria-controls={`artifact-preview-${id}`}
                        aria-selected={selected}
                        tabIndex={selected ? 0 : -1}
                        title={label}
                        className="campus-artifacts-tab-select"
                        onClick={() => onSelect(id)}
                        onKeyDown={(event) => handleTabKey(event, id)}
                      >
                        <OfficeIcon format={attachmentFormat(attachment)} />
                        <span>{label}</span>
                      </button>
                      <button
                        type="button"
                        aria-label={"Cerrar pestaña " + label}
                        title="Cerrar pestaña"
                        className="campus-artifacts-tab-close"
                        tabIndex={selected ? 0 : -1}
                        onClick={() => closeTab(id)}
                      >
                        <HugeiconsIcon icon={Cancel01Icon} size={16} aria-hidden="true" />
                      </button>
                    </div>
                  );
                })}
              </div>
              {visibleTabs.map(({ id, attachment }) => (
                <div
                  key={id}
                  className="campus-artifacts-tabpanel"
                  role="tabpanel"
                  id={`artifact-preview-${id}`}
                  aria-labelledby={`artifact-tab-${id}`}
                  hidden={id !== activeId}
                >
                  {open && id === activeId && <ArtifactPreview attachment={attachment} />}
                </div>
              ))}
            </>
          ) : (
            <div className="campus-artifacts-empty">
              {artifacts.length ? (
                <>
                  <h3>Archivos de esta conversación</h3>
                  <ul>
                    {artifacts.map(({ id, attachment }) => (
                      <li key={id}>
                        <button type="button" onClick={() => {
                          onSelect(id);
                          requestAnimationFrame(() => tabButtons.current.get(id)?.focus());
                        }}>
                          <OfficeIcon format={attachmentFormat(attachment)} />
                          <span>{labels.get(id) ?? attachment.filename}</span>
                        </button>
                      </li>
                    ))}
                  </ul>
                </>
              ) : <p>Los documentos que generes aparecerán aquí.</p>}
            </div>
          )}
        </div>
      </div>
    </aside>
  );
}
