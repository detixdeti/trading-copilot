import { useState, useCallback, useRef } from "react";
import type { Instrument } from "../api/typen";
import { suche } from "../api/client";

interface Props {
  onWahl: (instrument: Instrument) => void;
}

export default function Suche({ onWahl }: Props) {
  const [query, setQuery] = useState("");
  const [treffer, setTreffer] = useState<Instrument[]>([]);
  const [offen, setOffen] = useState(false);
  const [laden, setLaden] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const suchen = useCallback((text: string) => {
    if (timer.current) clearTimeout(timer.current);
    if (text.trim().length < 2) {
      setTreffer([]);
      setOffen(false);
      return;
    }
    timer.current = setTimeout(async () => {
      setLaden(true);
      try {
        const antwort = await suche(text);
        setTreffer(antwort.treffer);
        setOffen(antwort.treffer.length > 0);
      } catch {
        setTreffer([]);
        setOffen(false);
      } finally {
        setLaden(false);
      }
    }, 300);
  }, []);

  function waehlen(inst: Instrument) {
    onWahl(inst);
    setQuery(inst.name);
    setOffen(false);
  }

  return (
    <div className="relative w-full max-w-sm">
      <input
        type="text"
        value={query}
        placeholder="Suche (Name, ISIN, Ticker)…"
        className="w-full bg-slate-800 border border-slate-700 rounded px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-blue-500"
        onChange={(e) => {
          setQuery(e.target.value);
          suchen(e.target.value);
        }}
        onFocus={() => treffer.length > 0 && setOffen(true)}
        onBlur={() => setTimeout(() => setOffen(false), 150)}
      />
      {laden && (
        <span className="absolute right-3 top-2.5 text-slate-400 text-xs">…</span>
      )}
      {offen && (
        <ul className="absolute z-20 mt-1 w-full bg-slate-800 border border-slate-700 rounded shadow-lg max-h-60 overflow-y-auto">
          {treffer.map((inst) => (
            <li
              key={inst.isin}
              className="px-3 py-2 cursor-pointer hover:bg-slate-700 text-sm"
              onMouseDown={() => waehlen(inst)}
            >
              <span className="font-medium text-slate-100">{inst.name}</span>
              <span className="ml-2 text-slate-400 text-xs">{inst.yahoo}</span>
              <span className="ml-2 text-slate-500 text-xs">{inst.waehrung}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
