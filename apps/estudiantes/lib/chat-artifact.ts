import type { ChatAttachment } from "./history";

export type ChatArtifactPreview =
  | { format: "docx"; title: string; paragraphs: string[]; images: string[] }
  | { format: "xlsx"; title: string; rows: (string | null)[][] };

const word = "http://schemas.openxmlformats.org/wordprocessingml/2006/main";
const sheet = "http://schemas.openxmlformats.org/spreadsheetml/2006/main";
const metadata = "http://purl.org/dc/elements/1.1/";
const maxXmlSize = 2 * 1024 * 1024;
const maxRows = 500;
const maxColumns = 40;
const chartPath = /^word\/media\/image[1-4]\.png$/;
const maxChartSize = 512 * 1024;

function readXml(bytes: Uint8Array | undefined) {
  if (!bytes) throw new Error("Falta el contenido del archivo.");
  const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  if (/<!DOCTYPE/i.test(text)) throw new Error("El archivo contiene XML incompatible.");
  const document = new DOMParser().parseFromString(text, "application/xml");
  if (document.getElementsByTagName("parsererror").length) throw new Error("El archivo contiene XML inválido.");
  return document;
}

function wordPreview(document: Document, filename: string, files: Record<string, Uint8Array>): ChatArtifactPreview {
  const body = document.getElementsByTagNameNS(word, "body")[0];
  if (!body) throw new Error("No se encontró el documento de Word.");
  const paragraphs = Array.from(body.getElementsByTagNameNS(word, "p"), (paragraph) =>
    Array.from(paragraph.getElementsByTagNameNS(word, "*"), (node) => {
      if (node.localName === "t") return node.textContent ?? "";
      if (node.localName === "tab") return "\t";
      if (node.localName === "br" || node.localName === "cr") return "\n";
      return "";
    }).join(""),
  );
  const images = Object.keys(files).filter((path) => chartPath.test(path)).sort().flatMap((path) => {
    const bytes = files[path];
    if (bytes[0] !== 137 || bytes[1] !== 80 || bytes[2] !== 78 || bytes[3] !== 71) return [];
    let binary = "";
    for (let offset = 0; offset < bytes.length; offset += 8192) {
      binary += String.fromCharCode(...bytes.subarray(offset, offset + 8192));
    }
    return [`data:image/png;base64,${btoa(binary)}`];
  });
  return { format: "docx", title: paragraphs.shift() || filename, paragraphs, images };
}

function sheetPreview(document: Document, title: string): ChatArtifactPreview {
  const data = document.getElementsByTagNameNS(sheet, "sheetData")[0];
  if (!data) throw new Error("No se encontró la hoja de Excel.");
  const rows: (string | null)[][] = [];
  let width = 0;
  for (const row of Array.from(data.getElementsByTagNameNS(sheet, "row"))) {
    const number = Number(row.getAttribute("r"));
    if (!Number.isInteger(number) || number < 1 || number > maxRows) continue;
    const values: (string | null)[] = rows[number - 1] ?? [];
    rows[number - 1] = values;
    for (const cell of Array.from(row.getElementsByTagNameNS(sheet, "c"))) {
      const reference = cell.getAttribute("r")?.match(/^([A-Z]{1,2})[1-9][0-9]*$/);
      if (!reference) continue;
      const column = Array.from(reference[1]).reduce((index, letter) => index * 26 + letter.charCodeAt(0) - 64, 0);
      if (column > maxColumns) continue;

      const type = cell.getAttribute("t");
      let value = cell.getElementsByTagNameNS(sheet, "v")[0]?.textContent ?? null;
      if (type === "inlineStr") {
        value = Array.from(cell.getElementsByTagNameNS(sheet, "t"), (node) => node.textContent).join("");
      } else if (type === "b") {
        value = value === "1" ? "VERDADERO" : "FALSO";
      }
      values[column - 1] = value;
      width = Math.max(width, column);
    }
  }
  if (!width) throw new Error("La hoja está vacía.");
  return {
    format: "xlsx",
    title,
    rows: Array.from(rows, (row) => Array.from({ length: width }, (_, index) => row?.[index] ?? null)),
  };
}

export async function readChatArtifact(attachment: ChatAttachment): Promise<ChatArtifactPreview> {
  if (attachment.content_base64.length > maxXmlSize) throw new Error("El archivo excede el tamaño de vista previa.");
  const isWord = attachment.filename.toLowerCase().endsWith(".docx");
  const contentPath = isWord ? "word/document.xml" : "xl/worksheets/sheet1.xml";
  const metadataPath = "docProps/core.xml";
  const { unzipSync } = await import("fflate");
  const bytes = Uint8Array.from(atob(attachment.content_base64), (character) => character.charCodeAt(0));
  const files = unzipSync(bytes, {
    filter: (file) => {
      if (isWord && chartPath.test(file.name)) return file.originalSize <= maxChartSize && file.size <= maxChartSize;
      return (file.name === contentPath || (!isWord && file.name === metadataPath))
        && file.originalSize <= maxXmlSize && file.size <= maxXmlSize;
    },
  });
  const document = readXml(files[contentPath]);
  if (isWord) return wordPreview(document, attachment.filename, files);
  const title = files[metadataPath]
    ? readXml(files[metadataPath]).getElementsByTagNameNS(metadata, "title")[0]?.textContent
    : null;
  return sheetPreview(document, title || attachment.filename);
}
