"use client";

import Image from "next/image";
import { useEffect, useId, useRef, useState } from "react";
import { Cancel01Icon, Doc01Icon, Download01Icon, FileSpreadsheetIcon } from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";
import { downloadChatAttachment, type ChatAttachment } from "@/lib/history";
import { readChatArtifact, type ChatArtifactPreview } from "@/lib/chat-artifact";

function attachmentFormat(attachment: ChatAttachment) {
  return attachment.filename.toLowerCase().endsWith(".docx") ? "word" : "excel";
}

function OfficeIcon({ format }: { format: "word" | "excel" }) {
  return (
    <span className="campus-artifact-mark" data-format={format}>
      <HugeiconsIcon icon={format === "word" ? Doc01Icon : FileSpreadsheetIcon} size={22} aria-hidden="true" />
    </span>
  );
}

export default function ChatArtifact({ attachment, onOpen, active = false }: {
  attachment: ChatAttachment;
  onOpen: (attachment: ChatAttachment) => void;
  active?: boolean;
}) {
  const format = attachmentFormat(attachment);
  const typeLabel = format === "word" ? "Documento de Word" : "Hoja de Excel";

  return (
    <div className="campus-artifact-card" data-active={active}>
      <button
        type="button"
        className="campus-artifact-card-open"
        aria-label={`Abrir visor de ${attachment.filename}`}
        title={attachment.filename}
        aria-current={active || undefined}
        aria-controls={active ? "campus-artifact-sidebar" : undefined}
        onClick={() => onOpen(attachment)}
      >
        <OfficeIcon format={format} />
        <span className="campus-artifact-name">
          <strong>{attachment.filename}</strong>
          <span>{typeLabel}</span>
        </span>
      </button>
      <button
        type="button"
        className="campus-artifact-icon-button"
        aria-label={`Descargar ${attachment.filename}`}
        title="Descargar"
        onClick={() => downloadChatAttachment(attachment)}
      >
        <HugeiconsIcon icon={Download01Icon} size={19} aria-hidden="true" />
      </button>
    </div>
  );
}

function columnName(index: number) {
  let name = "";
  for (let column = index + 1; column > 0; column = Math.floor((column - 1) / 26)) {
    name = String.fromCharCode(65 + (column - 1) % 26) + name;
  }
  return name;
}

function Spreadsheet({ title, rows }: Extract<ChatArtifactPreview, { format: "xlsx" }>) {
  const columns = Math.max(0, ...rows.map((row) => row.length));
  return (
    <section className="campus-artifact-workbook" aria-label="Hoja de cálculo">
      <h3>{title}</h3>
      <div className="campus-artifact-sheet-scroll" tabIndex={0} role="region" aria-label="Celdas">
        <table className="campus-artifact-sheet" aria-label={title}>
          <thead>
            <tr>
              <td aria-hidden="true" />
              {Array.from({ length: columns }, (_, index) => <th key={index} scope="col">{columnName(index)}</th>)}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, rowIndex) => (
              <tr key={rowIndex}>
                <th scope="row">{rowIndex + 1}</th>
                {Array.from({ length: columns }, (_, index) => <td key={index}>{row[index]}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function WordDocument({ title, paragraphs, images }: Extract<ChatArtifactPreview, { format: "docx" }>) {
  return (
    <article className="campus-artifact-document">
      <h3>{title}</h3>
      {paragraphs.map((paragraph, index) => paragraph.trim() ? <p key={index}>{paragraph}</p> : null)}
      {images?.map((source, index) => (
        <Image
          key={index}
          src={source}
          alt={`Imagen ${index + 1} del documento`}
          width={1000}
          height={600}
          unoptimized
        />
      ))}
    </article>
  );
}

type PreviewResult = { attachment: ChatAttachment; preview: ChatArtifactPreview | "error" };

export function ArtifactSidebar({ attachment, onClose }: { attachment: ChatAttachment; onClose: () => void }) {
  const closeButton = useRef<HTMLButtonElement>(null);
  const titleId = useId();
  const [result, setResult] = useState<PreviewResult | null>(null);
  const preview = result?.attachment === attachment ? result.preview : "loading";

  useEffect(() => {
    let cancelled = false;
    closeButton.current?.focus();
    readChatArtifact(attachment).then(
      (value) => { if (!cancelled) setResult({ attachment, preview: value }); },
      () => { if (!cancelled) setResult({ attachment, preview: "error" }); },
    );
    return () => { cancelled = true; };
  }, [attachment]);

  return (
    <aside
      className="campus-artifact-sidebar"
      id="campus-artifact-sidebar"
      aria-labelledby={titleId}
      onKeyDown={(event) => {
        if (event.key !== "Escape" || event.nativeEvent.isComposing) return;
        event.stopPropagation();
        onClose();
      }}
    >
      <header className="campus-artifact-header">
        <OfficeIcon format={attachmentFormat(attachment)} />
        <h2 id={titleId} title={attachment.filename}>{attachment.filename}</h2>
        <button
          type="button"
          className="campus-artifact-icon-button"
          title="Descargar"
          aria-label={`Descargar ${attachment.filename}`}
          onClick={() => downloadChatAttachment(attachment)}
        >
          <HugeiconsIcon icon={Download01Icon} size={20} aria-hidden="true" />
        </button>
        <button
          ref={closeButton}
          type="button"
          className="campus-artifact-icon-button"
          title="Cerrar visor"
          aria-label="Cerrar visor"
          onClick={onClose}
        >
          <HugeiconsIcon icon={Cancel01Icon} size={20} aria-hidden="true" />
        </button>
      </header>
      <div className="campus-artifact-body" aria-busy={preview === "loading"}>
        {preview === "loading" && <p className="campus-subtle" role="status">Preparando vista previa…</p>}
        {preview === "error" && (
          <p className="campus-notice campus-notice-warning" role="alert">No se pudo abrir la vista previa. Descarga el archivo para consultarlo.</p>
        )}
        {typeof preview === "object" && (
          preview.format === "docx" ? <WordDocument {...preview} /> : <Spreadsheet {...preview} />
        )}
      </div>
    </aside>
  );
}
