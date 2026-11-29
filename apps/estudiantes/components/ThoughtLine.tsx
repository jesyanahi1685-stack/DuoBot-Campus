import SparklesIcon from "@hugeicons/core-free-icons/SparklesIcon";
import { HugeiconsIcon } from "@hugeicons/react";
import "./ThoughtLine.css";

export default function ThoughtLine({ slow }: { slow: boolean }) {
  return (
    <div className="thought-line">
      <HugeiconsIcon icon={SparklesIcon} size={17} className="thought-line-glyph" aria-hidden="true" />
      <span className="thought-line-label">
        {slow ? "DuoBot sigue trabajando en tu consulta…" : "DuoBot está pensando…"}
      </span>
    </div>
  );
}
