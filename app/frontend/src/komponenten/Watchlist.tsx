import type { Instrument } from "../api/typen";

interface Props {
  eintraege: Instrument[];
  aktiveIsin: string;
  onWahl: (isin: string) => void;
  onEntfernen: (isin: string) => void;
}

export default function Watchlist({ eintraege, aktiveIsin, onWahl, onEntfernen }: Props) {
  if (eintraege.length === 0) {
    return (
      <div className="text-slate-500 text-xs px-2 py-4 text-center">
        Watchlist leer — suche ein Instrument
      </div>
    );
  }

  return (
    <ul className="space-y-0.5">
      {eintraege.map((inst) => (
        <li
          key={inst.isin}
          className={`flex items-center justify-between px-2 py-1.5 rounded cursor-pointer text-sm group
            ${inst.isin === aktiveIsin ? "bg-slate-700 text-white" : "hover:bg-slate-800 text-slate-300"}`}
          onClick={() => onWahl(inst.isin)}
        >
          <span className="truncate flex-1 min-w-0 mr-2">
            <span className="font-medium">{inst.yahoo}</span>
            <span className="ml-1.5 text-xs text-slate-500">{inst.waehrung}</span>
          </span>
          <button
            className="opacity-0 group-hover:opacity-100 text-slate-500 hover:text-red-400 text-xs px-1 transition-opacity"
            onClick={(e) => {
              e.stopPropagation();
              onEntfernen(inst.isin);
            }}
            title="Entfernen"
          >
            ✕
          </button>
        </li>
      ))}
    </ul>
  );
}
