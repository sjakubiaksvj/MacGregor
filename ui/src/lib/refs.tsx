import { Fragment } from "react";
import { HYP } from "@/data";

/** Turns belief codes inside a sentence ("(H11)", "under H11") into links named the way a manager would say them. */
export function RefText({ text, onOpen }: { text: string; onOpen?: (id: string) => void }) {
  const parts = text.split(/\b(H1[0-6]|H[1-9])\b/);
  return (
    <>
      {parts.map((part, i) => {
        const h = i % 2 === 1 ? HYP[part] : undefined;
        if (!h) return <Fragment key={i}>{part}</Fragment>;
        if (!onOpen) return <Fragment key={i}>“{h.card.short}”</Fragment>;
        return (
          <button
            key={i}
            type="button"
            onClick={() => onOpen(h.id)}
            className="cursor-pointer font-medium text-steel underline decoration-steel/40 underline-offset-2 hover:decoration-steel"
          >
            {h.card.short.toLowerCase()}
          </button>
        );
      })}
    </>
  );
}
