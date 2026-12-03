import { useState, useEffect } from "react";
import type { IdeenAntwort, IdeenGrund } from "../api/typen";
import { ideenLaden } from "../api/client";

interface Props {
  isin: string;
}

function PunkteBalken({ wert, max = 100 }: { wert: number; max?: number }) {
  const prozent = Math.min(100, Math.max(0, (wert / max) * 100));
  const farbe =
    prozent >= 60 ? "bg-green-500" : prozent >= 40 ? "bg-yellow-500" : "bg-red-500";
  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 h-1.5 bg-slate-700 rounded-full overflow-hidden">
        <div className={`h-full ${farbe} rounded-full`} style={{ width: `${prozent}%` }} />
      </div>
      <span className="text-xs tabular-nums text-slate-300 w-8 text-right">{wert}</span>
    </div>
  );
}

function GrundZeile({ grund }: { grund: IdeenGrund }) {
  const positiv = grund.punkte >= 0;
  return (
    <div className="flex items-start gap-2 text-xs">
      <span className={`mt-0.5 font-bold ${positiv ? "text-green-400" : "text-red-400"}`}>
        {positiv ? "+" : ""}{grund.punkte}
      </span>
      <span className="text-slate-300">{grund.text}</span>
    </div>
  );
}

export default function IdeenBox({ isin }: Props) {
  const [daten, setDaten] = useState<IdeenAntwort | null>(null);
  const [laden, setLaden] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);

  useEffect(() => {
    if (!isin) return;
    setLaden(true);
    setFehler(null);
    ideenLaden(isin)
      .then(setDaten)
      .catch((e) => setFehler(e instanceof Error ? e.message : "Fehler"))
      .finally(() => setLaden(false));
  }, [isin]);

  if (laden && !daten) {
    return (
      <div className="animate-pulse space-y-3 p-2">
        <div className="h-4 w-24 bg-slate-700 rounded" />
        <div className="h-2 bg-slate-800 rounded" />
        <div className="space-y-2">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-3 bg-slate-800 rounded" />
          ))}
        </div>
      </div>
    );
  }

  if (fehler) {
    return (
      <p className="text-xs text-red-400 px-1 py-4 text-center">{fehler}</p>
    );
  }

  if (!daten) return null;

  return (
    <div className="space-y-4 p-1">
      {/* Kopf */}
      <div className="flex items-center justify-between">
        <div>
          <span className="text-sm font-semibold text-slate-100">{daten.symbol}</span>
          <span className="ml-2 text-xs text-slate-500">{daten.stand}</span>
        </div>
        <span className="text-sm font-bold px-2 py-0.5 rounded bg-slate-800 text-slate-200">
          {daten.urteil}
        </span>
      </div>

      {/* Punkte */}
      <div>
        <div className="flex justify-between text-xs text-slate-400 mb-1">
          <span>Gesamt-Score</span>
        </div>
        <PunkteBalken wert={daten.punkte} />
        {daten.punkte_chart != null && (
          <div className="mt-1">
            <div className="flex justify-between text-xs text-slate-500 mb-0.5">
              <span>Chart</span>
            </div>
            <PunkteBalken wert={daten.punkte_chart} />
          </div>
        )}
        {daten.punkte_news != null && (
          <div className="mt-1">
            <div className="flex justify-between text-xs text-slate-500 mb-0.5">
              <span>News</span>
            </div>
            <PunkteBalken wert={daten.punkte_news} />
          </div>
        )}
      </div>

      {/* Gründe */}
      {daten.gruende.length > 0 && (
        <div className="space-y-1.5">
          <p className="text-xs font-medium text-slate-400">Signale</p>
          {daten.gruende.map((g, i) => (
            <GrundZeile key={i} grund={g} />
          ))}
        </div>
      )}

      {/* Stop / Ziel */}
      {(daten.regel_stop != null || daten.regel_ziel != null) && (
        <div className="flex gap-4">
          {daten.regel_stop != null && (
            <div className="text-xs">
              <span className="text-slate-500">Stop</span>
              <span className="ml-1 tabular-nums text-red-300">
                {new Intl.NumberFormat("de-DE", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(daten.regel_stop)}
              </span>
            </div>
          )}
          {daten.regel_ziel != null && (
            <div className="text-xs">
              <span className="text-slate-500">Ziel</span>
              <span className="ml-1 tabular-nums text-green-300">
                {new Intl.NumberFormat("de-DE", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(daten.regel_ziel)}
              </span>
            </div>
          )}
        </div>
      )}

      {/* Rückblick */}
      <div className="bg-slate-800/50 rounded p-2 space-y-1">
        <p className="text-xs font-medium text-slate-400">Rückblick</p>
        <div className="grid grid-cols-2 gap-x-4 gap-y-0.5 text-xs">
          <span className="text-slate-500">Signale</span>
          <span className="tabular-nums text-slate-300">{daten.rueckblick.signale}</span>
          <span className="text-slate-500">Treffer</span>
          <span className="tabular-nums text-slate-300">{daten.rueckblick.treffer_prozent.toFixed(0)} %</span>
          <span className="text-slate-500">Ø Ergebnis</span>
          <span className="tabular-nums text-slate-300">{daten.rueckblick.schnitt_prozent.toFixed(1)} %</span>
          <span className="text-slate-500">Schlechtester</span>
          <span className="tabular-nums text-red-300">{daten.rueckblick.schlechtester_prozent.toFixed(1)} %</span>
        </div>
      </div>

      {/* Ereignisrisiken */}
      {daten.ereignis_risiken.length > 0 && (
        <div>
          <p className="text-xs font-medium text-amber-400 mb-1">Ereignisrisiken</p>
          <ul className="space-y-0.5">
            {daten.ereignis_risiken.map((r, i) => (
              <li key={i} className="text-xs text-slate-400">• {r}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Schlagzeilen */}
      {daten.schlagzeilen.length > 0 && (
        <div>
          <p className="text-xs font-medium text-slate-400 mb-1">News</p>
          <ul className="space-y-1.5">
            {daten.schlagzeilen.slice(0, 3).map((s, i) => (
              <li key={i} className="text-xs text-slate-300">
                <span className="text-slate-500 mr-1">{s.quelle}</span>
                {s.titel}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Fußzeile */}
      <p className="text-xs text-slate-600 border-t border-slate-800 pt-2">{daten.fusszeile}</p>
    </div>
  );
}
