import { useState, useEffect } from "react";
import { strategieLaden } from "../api/client";
import type { StrategieAntwort } from "../api/typen";

const STRATEGIEN = [
  { name: "ausbruch20", label: "20-Tage-Ausbruch" },
  { name: "ma_kreuz", label: "MA-Kreuzung (20/50)" },
  { name: "orb", label: "Eröffnungs-Ausbruch" },
];

interface Props {
  isin: string;
  aktiveName: string;
  onNameChange: (name: string) => void;
}

export default function StrategiePanel({ isin, aktiveName, onNameChange }: Props) {
  const [daten, setDaten] = useState<StrategieAntwort | null>(null);
  const [laden, setLaden] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);
  const [seite, setSeite] = useState<"long" | "short">("long");

  useEffect(() => {
    if (!isin) return;
    setLaden(true);
    setFehler(null);
    strategieLaden(isin, aktiveName, seite)
      .then(setDaten)
      .catch((e) => setFehler(e instanceof Error ? e.message : "Fehler"))
      .finally(() => setLaden(false));
  }, [isin, aktiveName, seite]);

  const kz = daten?.kennzahlen;

  return (
    <div className="max-w-lg space-y-3">
      {/* Auswahl */}
      <div className="flex flex-wrap gap-2 items-center">
        {STRATEGIEN.map((s) => (
          <button
            key={s.name}
            onClick={() => onNameChange(s.name)}
            className={`px-3 py-1 text-xs rounded transition-colors ${
              s.name === aktiveName
                ? "bg-blue-600 text-white"
                : "bg-slate-800 text-slate-400 hover:bg-slate-700"
            }`}
          >
            {s.label}
          </button>
        ))}
        <div className="flex gap-1 ml-auto">
          {(["long", "short"] as const).map((s) => (
            <button
              key={s}
              onClick={() => setSeite(s)}
              className={`px-2 py-1 text-xs rounded ${
                seite === s ? "bg-emerald-700 text-white" : "bg-slate-800 text-slate-400"
              }`}
            >
              {s === "long" ? "Long" : "Short"}
            </button>
          ))}
        </div>
      </div>

      {/* Status */}
      {laden && <p className="text-slate-500 text-sm">Lade Strategie…</p>}
      {fehler && (
        <div className="bg-red-900/40 border border-red-700 rounded px-3 py-2 text-sm text-red-300">
          {fehler}
        </div>
      )}

      {daten && !laden && (
        <>
          {/* Regel */}
          <div className="bg-slate-800/50 rounded p-3 text-xs text-slate-400">
            <p className="font-semibold text-slate-300 mb-1">{daten.titel}</p>
            <p>{daten.regel}</p>
            {daten.von && (
              <p className="mt-1 text-slate-500">
                Zeitraum: {daten.von} – {daten.bis}
              </p>
            )}
          </div>

          {/* Kennzahlen */}
          {kz && (
            <div className="grid grid-cols-2 gap-2">
              <Kachel label="Trades" wert={String(kz.anzahl)} />
              <Kachel
                label="Treffer"
                wert={kz.anzahl > 0 ? `${kz.treffer_prozent.toFixed(1)} %` : "–"}
              />
              <Kachel
                label="Ø Ergebnis"
                wert={kz.anzahl > 0 ? `${kz.schnitt_prozent > 0 ? "+" : ""}${kz.schnitt_prozent.toFixed(2)} %` : "–"}
                farbe={kz.schnitt_prozent > 0 ? "green" : kz.schnitt_prozent < 0 ? "red" : undefined}
              />
              <Kachel
                label="Bester / Schlechtester"
                wert={
                  kz.anzahl > 0
                    ? `+${kz.bester_prozent.toFixed(2)} % / ${kz.schlechtester_prozent.toFixed(2)} %`
                    : "–"
                }
              />
            </div>
          )}

          {kz?.hinweis && (
            <p className="text-xs text-amber-400">{kz.hinweis}</p>
          )}

          {/* Signale */}
          {daten.signale.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-slate-400 mb-1">
                Signale ({daten.signale.length})
              </p>
              <div className="space-y-1 max-h-48 overflow-y-auto">
                {daten.signale.map((sig) => (
                  <div
                    key={sig.t}
                    className="flex items-center gap-2 text-xs bg-slate-800/50 rounded px-2 py-1"
                  >
                    <span
                      className={`w-2 h-2 rounded-full shrink-0 ${
                        sig.richtung === "hoch" ? "bg-emerald-500" : "bg-red-500"
                      }`}
                    />
                    <span className="text-slate-400">
                      {new Date(sig.t * 1000).toLocaleDateString("de-DE")}
                    </span>
                    <span className="text-slate-300">{sig.text}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {daten.signale.length === 0 && kz?.anzahl === 0 && (
            <p className="text-xs text-slate-500">Keine Signale im gewählten Zeitraum.</p>
          )}

          <p className="text-xs text-slate-600">{daten.fusszeile}</p>
        </>
      )}
    </div>
  );
}

function Kachel({
  label,
  wert,
  farbe,
}: {
  label: string;
  wert: string;
  farbe?: "green" | "red";
}) {
  const textFarbe =
    farbe === "green"
      ? "text-emerald-400"
      : farbe === "red"
      ? "text-red-400"
      : "text-slate-200";
  return (
    <div className="bg-slate-800/60 rounded p-2">
      <p className="text-slate-500 text-xs">{label}</p>
      <p className={`font-semibold text-sm mt-0.5 ${textFarbe}`}>{wert}</p>
    </div>
  );
}
