import type { Zeitraum } from "../api/typen";

const ZEITRAEUME: { wert: Zeitraum; label: string }[] = [
  { wert: "5m", label: "5m" },
  { wert: "15m", label: "15m" },
  { wert: "1d", label: "Tag" },
  { wert: "1w", label: "Woche" },
];

interface Props {
  aktiv: Zeitraum;
  onChange: (z: Zeitraum) => void;
}

export default function ZeitraumWahl({ aktiv, onChange }: Props) {
  return (
    <div className="flex gap-1">
      {ZEITRAEUME.map(({ wert, label }) => (
        <button
          key={wert}
          onClick={() => onChange(wert)}
          className={`px-2.5 py-1 rounded text-xs font-medium transition-colors
            ${aktiv === wert
              ? "bg-blue-600 text-white"
              : "bg-slate-800 text-slate-400 hover:bg-slate-700 hover:text-slate-200"
            }`}
        >
          {label}
        </button>
      ))}
    </div>
  );
}
