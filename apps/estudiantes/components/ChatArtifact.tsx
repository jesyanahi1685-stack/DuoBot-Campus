"use client";

import { useEffect, useId, useRef, useState } from "react";
import { Cancel01Icon } from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";
import { downloadChatAttachment, type ChatAttachment } from "@/lib/history";
import { readChatArtifact, type ChatArtifactPreview } from "@/lib/chat-artifact";

type PreviewState = ChatArtifactPreview | "loading" | "error";

function ArtifactDialog({ attachment, onClose }: { attachment: ChatAttachment; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const titleId = useId();
  const [preview, setPreview] = useState<PreviewState>("loading");

  useEffect(() => {
    const element = dialog.current;
    if (!element) return;
    let cancelled = false;
    element.showModal();
    closeButton.current?.focus();
    readChatArtifact(attachment).then(
      (result) => { if (!cancelled) setPreview(result); },
      () => { if (!cancelled) setPreview("error"); },
    );
    return () => {
      cancelled = true;
      element.close();
    };
  }, [attachment]);

  function close() {
    dialog.current?.close();
    onClose();
  }

  return (
    <dialog
      ref={dialog}
      className="campus-artifact-dialog"
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault();
        event.stopPropagation();
        close();
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget) close();
      }}
      onKeyDown={(event) => {
        if (event.key === "Escape") event.stopPropagation();
      }}
    >
      <div className="campus-artifact-panel">
        <header className="campus-artifact-header">
          <div>
            <p>{attachment.filename.toLowerCase().endsWith(".docx") ? "Word" : "Excel"}</p>
            <h2 id={titleId}>{attachment.filename}</h2>
          </div>
          <div className="campus-artifact-actions">
            <button type="button" className="campus-button campus-button-secondary" onClick={() => downloadChatAttachment(attachment)}>
              Descargar
            </button>
            <button ref={closeButton} type="button" className="campus-artifact-close" onClick={close} aria-label="Cerrar visor">
              <HugeiconsIcon icon={Cancel01Icon} size={20} aria-hidden="true" />
            </button>
          </div>
        </header>
        <div className="campus-artifact-body">
          {preview === "loading" && <p className="campus-subtle" role="status">Preparando vista previa…</p>}
          {preview === "error" && <p className="campus-notice campus-notice-warning" role="alert">No se pudo abrir la vista previa. Descarga el archivo para consultarlo.</p>}
          {typeof preview === "object" && (
            <>
              <h3>{preview.title}</h3>
              {preview.format === "docx" ? (
                <div className="campus-artifact-document">
                  {preview.paragraphs.map((paragraph, index) => <p key={index}>{paragraph}</p>)}
                </div>
              ) : (
                <div className="campus-table-wrap campus-artifact-sheet" tabIndex={0} role="region" aria-label="Hoja de cálculo">
                  <table aria-label={preview.title}>
                    <tbody>
                      {preview.rows.map((row, rowIndex) => (
                        <tr key={rowIndex}>
                          {row.map((cell, colIndex) => rowIndex === 0
                            ? <th key={colIndex} scope="col">{cell}</th>
                            : <td key={colIndex}>{cell}</td>)}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </dialog>
  );
}

export default function ChatArtifact({ attachment }: { attachment: ChatAttachment }) {
  const [open, setOpen] = useState(false);
  const filenameId = useId();
  return (
    <div className="campus-chat-download">
      <p id={filenameId}>{attachment.filename}</p>
      <div className="campus-artifact-actions">
        <button
          type="button"
          className="campus-button campus-button-secondary"
          aria-haspopup="dialog"
          aria-describedby={filenameId}
          onClick={() => setOpen(true)}
        >
          Abrir visor
        </button>
        <button
          type="button"
          className="campus-button campus-button-secondary"
          aria-label={`Descargar ${attachment.filename}`}
          onClick={() => downloadChatAttachment(attachment)}
        >
          Descargar
        </button>
      </div>
      {open && <ArtifactDialog attachment={attachment} onClose={() => setOpen(false)} />}
    </div>
  );
}
