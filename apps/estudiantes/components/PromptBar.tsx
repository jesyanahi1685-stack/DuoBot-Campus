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
  { name: "Buscar en la web", icon: Globe02Icon },
  { name: "Datos estudiantiles", icon: ChartLineData01Icon },
  { name: "Documentos", icon: File02Icon },
  { name: "Correo", icon: Mail01Icon },
  { name: "Calendario", icon: Calendar03Icon },
];

const fileTypes = ".txt,.md,.csv,.json,.tsv";

type RecognitionResult = { isFinal: boolean; 0: { transcript: string } };
type Recognition = EventTarget & {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((event: Event & { resultIndex: number; results: ArrayLike<RecognitionResult> }) => void) | null;
  onerror: ((event: Event & { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
};

type RecognitionWindow = Window & {
  SpeechRecognition?: new () => Recognition;
  webkitSpeechRecognition?: new () => Recognition;
};

function recognitionConstructor() {
  const browser = window as RecognitionWindow;
  return browser.SpeechRecognition ?? browser.webkitSpeechRecognition;
}

export default function PromptBar({ children, canSend, busy, onDictation, onFiles }: {
  children: ReactNode;
  canSend: boolean;
  busy: boolean;
  onDictation: (text: string) => void;
  onFiles: (files: File[]) => void;
}) {
  const [open, setOpen] = useState(false);
  const [supported, setSupported] = useState(false);
  const [dictation, setDictation] = useState<"idle" | "listening" | "stopping">("idle");
  const [voiceError, setVoiceError] = useState("");
  const root = useRef<HTMLDivElement>(null);
  const plus = useRef<HTMLButtonElement>(null);
  const picker = useRef<HTMLInputElement>(null);
  const recognition = useRef<Recognition | null>(null);
  const acceptDictation = useRef(onDictation);
  const id = useId();
  const reduceMotion = useReducedMotion();

  useEffect(() => {
    setSupported(Boolean(recognitionConstructor()));
    return () => {
      const active = recognition.current;
      recognition.current = null;
      if (active) {
        active.onresult = active.onerror = active.onend = null;
        active.abort();
      }
    };
  }, []);

  useEffect(() => { acceptDictation.current = onDictation; }, [onDictation]);

  useEffect(() => {
    const active = recognition.current;
    if (busy && active) {
      active.onresult = null;
      active.abort();
    }
  }, [busy]);

  useEffect(() => {
    if (!open) return;
    const dismiss = (event: PointerEvent) => {
      if (event.target instanceof Node && !root.current?.contains(event.target)) setOpen(false);
    };
    document.addEventListener("pointerdown", dismiss);
    return () => document.removeEventListener("pointerdown", dismiss);
  }, [open]);

  function toggleDictation() {
    if (recognition.current) {
      setDictation("stopping");
      recognition.current.stop();
      return;
    }
    const SpeechRecognition = recognitionConstructor();
    if (!SpeechRecognition) return;
    const active = new SpeechRecognition();
    active.lang = "es-MX";
    active.interimResults = false;
    active.continuous = true;
    active.onresult = (event) => {
      const words = Array.from(event.results).slice(event.resultIndex)
        .filter((result) => result.isFinal)
        .map((result) => result[0].transcript.trim())
        .filter(Boolean)
        .join(" ");
      if (words) acceptDictation.current(words);
    };
    active.onerror = (event) => {
      if (event.error === "aborted") return;
      if (event.error === "not-allowed" || event.error === "service-not-allowed") {
        setVoiceError("Permite el acceso al micrófono para usar el dictado.");
      } else if (event.error === "no-speech") {
        setVoiceError("No se detectó voz. Intenta dictar de nuevo.");
      } else {
        setVoiceError("No se pudo usar el dictado. Revisa el micrófono e inténtalo de nuevo.");
      }
    };
    active.onend = () => {
      recognition.current = null;
      setDictation("idle");
    };
    recognition.current = active;
    setVoiceError("");
    try {
      active.start();
      setDictation("listening");
    } catch {
      recognition.current = null;
      setVoiceError("No se pudo activar el dictado.");
    }
  }

  function attach(files: FileList | null) {
    if (busy || !files?.length) return;
    onFiles(Array.from(files));
    setOpen(false);
    plus.current?.focus();
  }

  const micLabel = !supported ? "Dictado no disponible en este navegador"
    : dictation === "idle" ? "Dictar por voz" : "Detener dictado";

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
      {voiceError && <p className="prompt-bar-voice-status" role="status">{voiceError}</p>}
      {dictation !== "idle" && (
        <p className="prompt-bar-voice-status" role="status">
          {dictation === "listening" ? "Escuchando…" : "Terminando el dictado…"}
        </p>
      )}
      <input
        ref={picker}
        type="file"
        accept={fileTypes}
        multiple
        hidden
        onChange={(event) => {
          attach(event.currentTarget.files);
          event.currentTarget.value = "";
        }}
      />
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
              onDragOver={(event) => {
                if (event.dataTransfer.types.includes("Files")) {
                  event.preventDefault();
                  event.dataTransfer.dropEffect = busy ? "none" : "copy";
                }
              }}
              onDrop={(event) => {
                event.preventDefault();
                attach(event.dataTransfer.files);
              }}
            >
              <button
                type="button"
                className="campus-menu-row prompt-bar-file-option"
                disabled={busy}
                onClick={() => picker.current?.click()}
              >
                <HugeiconsIcon icon={Attachment01Icon} size={17} aria-hidden="true" />
                <span>Adjuntar archivos de texto</span>
              </button>
              <p>TXT, MD, CSV, JSON y TSV</p>
              <p>Próximamente</p>
              <ul>
                {sources.map(({ name, icon }) => (
                  <li key={name}><HugeiconsIcon icon={icon} size={17} aria-hidden="true" />{name}</li>
                ))}
              </ul>
            </motion.div>
          )}
        </div>
        <button
          type="button"
          className="prompt-bar-tool prompt-bar-mic"
          aria-label={micLabel}
          title={micLabel}
          aria-pressed={dictation !== "idle"}
          disabled={!supported || busy || dictation === "stopping"}
          onClick={toggleDictation}
        >
          <HugeiconsIcon icon={Mic01Icon} size={19} aria-hidden="true" />
        </button>
        <button type="submit" className="campus-button campus-send" disabled={busy || !canSend} aria-label="Enviar">
          <HugeiconsIcon icon={ArrowUp01Icon} size={21} strokeWidth={2.25} aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}
