import type { Schalter } from "../zustand/schalter";

interface Props {
  schalter: Schalter;
  onChange: (s: Schalter) => void;
}

const HAUPT_EBENEN = [
  { key: "volumen", label: "Volumen" },
  { key: "ma", label: "MA 20/50/200" },
  { key: "bollinger", label: "Bollinger" },
  { key: "rsi", label: "RSI (14)" },
  { key: "zonen", label: "Zonen" },
  { key: "trendlinien", label: "Trendlinien" },
  { key: "donchian", label: "Donchian" },
  { key: "eroeffnung", label: "Eröffnung" },
  { key: "stop", label: "ATR-Stop" },
] as const;

type EbenenKey = keyof Schalter["ebenen"];

export default function EbenenSchalter({ schalter, onChange }: Props) {
  function toggle(key: EbenenKey) {
    onChange({
      ...schalter,
      ebenen: { ...schalter.ebenen, [key]: !schalter.ebenen[key] },
    });
  }

  return (
    <div className="p-3">
      <div className="text-xs text-slate-400 mb-2 uppercase tracking-wider font-medium">
        Ebenen
      </div>
      <div className="grid grid-cols-2 gap-1">
        {HAUPT_EBENEN.map(({ key, label }) => (
          <button
            key={key}
            onClick={() => toggle(key)}
            className={`flex items-center gap-2 px-2 py-1 rounded text-xs min-h-[44px] text-left transition-colors ${
              schalter.ebenen[key]
                ? "bg-blue-600/20 text-blue-300 border border-blue-600/40"
                : "bg-slate-800 text-slate-400 border border-slate-700 hover:bg-slate-700"
            }`}
          >
            <span
              className={`w-2 h-2 rounded-full shrink-0 ${
                schalter.ebenen[key] ? "bg-blue-400" : "bg-slate-600"
              }`}
            />
            {label}
          </button>
        ))}
      </div>

      {schalter.ebenen.stop && (
        <button
          onClick={() => toggle("atr_aus_zeitraum")}
          className={`mt-1 flex items-center gap-2 px-2 py-1 rounded text-xs w-full min-h-[36px] text-left transition-colors ${
            schalter.ebenen.atr_aus_zeitraum
              ? "bg-amber-600/20 text-amber-300 border border-amber-600/40"
              : "bg-slate-800 text-slate-500 border border-slate-700 hover:bg-slate-700"
          }`}
        >
          <span
            className={`w-1.5 h-1.5 rounded-full shrink-0 ${
              schalter.ebenen.atr_aus_zeitraum ? "bg-amber-400" : "bg-slate-600"
            }`}
          />
          ATR aus gewähltem Zeitraum
        </button>
      )}
    </div>
  );
}
