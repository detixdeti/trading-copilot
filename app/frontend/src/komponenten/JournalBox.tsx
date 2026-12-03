import { useState, useEffect } from "react";
import type { JournalAntwort, JournalTrade } from "../api/typen";
import type { LiveKursEvent } from "../api/live";
import { journalLaden } from "../api/client";

interface Props {
  isin: string;
  livePreis?: LiveKursEvent | null;
}

function preisFormat(wert: number, dezimal = 2): string {
  return new Intl.NumberFormat("de-DE", {
    minimumFractionDigits: dezimal,
    maximumFractionDigits: dezimal,
  }).format(wert);
}

function PnlBadge({ pnl }: { pnl: JournalTrade["live"] }) {
  if (!pnl) return null;
  const positiv = pnl.gewinn_eur >= 0;
  return (
    <span
      className={`text-xs font-medium tabular-nums px-1.5 py-0.5 rounded ${
        positiv ? "bg-green-900/50 text-green-300" : "bg-red-900/50 text-red-300"
      }`}
    >
      {positiv ? "+" : ""}
      {preisFormat(pnl.gewinn_eur)} € ({positiv ? "+" : ""}
      {preisFormat(pnl.gewinn_prozent, 1)} %)
      {pnl.geschaetzt && <span className="text-slate-500 ml-1">~</span>}
    </span>
  );
}

function TradeZeile({ trade }: { trade: JournalTrade }) {
  const [offen, setOffen] = useState(false);

  return (
    <div className="border border-slate-800 rounded bg-slate-900/50">
      <button
        onClick={() => setOffen((v) => !v)}
        className="w-full flex items-center gap-2 px-3 py-2 text-left"
      >
        <span
          className={`text-xs font-bold px-1 rounded ${
            trade.seite === "long" ? "bg-green-900/50 text-green-400" : "bg-red-900/50 text-red-400"
          }`}
        >
          {trade.seite.toUpperCase()}
        </span>
        <span className="text-sm text-slate-200 flex-1 truncate">{trade.name}</span>
        <PnlBadge pnl={trade.live} />
        <span className="text-slate-600 text-xs">{offen ? "▲" : "▼"}</span>
      </button>

      {offen && (
        <div className="px-3 pb-3 border-t border-slate-800 mt-0 pt-2 space-y-1">
          <div className="flex justify-between text-xs text-slate-400">
            <span>Einstieg</span>
            <span className="tabular-nums text-slate-200">{preisFormat(trade.kaufkurs)}</span>
          </div>
          <div className="flex justify-between text-xs text-slate-400">
            <span>Stück offen</span>
            <span className="tabular-nums text-slate-200">{trade.stueck_offen}</span>
          </div>
          {trade.linien.map((l, i) => (
            <div key={i} className="flex justify-between text-xs text-slate-400">
              <span>{l.text}</span>
              <span className="tabular-nums text-slate-200">{preisFormat(l.preis)}</span>
            </div>
          ))}
          {trade.live?.ko_abstand_prozent != null && (
            <div className="flex justify-between text-xs text-slate-400">
              <span>KO-Abstand</span>
              <span
                className={`tabular-nums font-medium ${
                  trade.live.ko_abstand_prozent < 0.05 ? "text-red-400" : "text-slate-200"
                }`}
              >
                {preisFormat(trade.live.ko_abstand_prozent * 100, 1)} %
              </span>
            </div>
          )}
          {trade.hinweis && (
            <p className="text-xs text-amber-400 pt-1">{trade.hinweis}</p>
          )}
          {trade.live?.hinweis && (
            <p className="text-xs text-slate-500 pt-1">{trade.live.hinweis}</p>
          )}
        </div>
      )}
    </div>
  );
}

export default function JournalBox({ isin, livePreis }: Props) {
  const [daten, setDaten] = useState<JournalAntwort | null>(null);
  const [laden, setLaden] = useState(false);

  useEffect(() => {
    if (!isin) return;
    setLaden(true);
    journalLaden(isin)
      .then(setDaten)
      .catch(() => setDaten(null))
      .finally(() => setLaden(false));
  }, [isin, livePreis?.preis]);

  if (laden && !daten) {
    return (
      <div className="animate-pulse space-y-2">
        {[1, 2].map((i) => (
          <div key={i} className="h-10 bg-slate-800 rounded" />
        ))}
      </div>
    );
  }

  if (!daten || !daten.gefunden) {
    return (
      <p className="text-xs text-slate-500 px-1 py-4 text-center">
        Kein Journal gefunden
      </p>
    );
  }

  if (daten.trades.length === 0) {
    return (
      <p className="text-xs text-slate-500 px-1 py-4 text-center">
        Keine offenen Trades für dieses Instrument
      </p>
    );
  }

  return (
    <div className="space-y-2">
      {daten.trades.map((trade) => (
        <TradeZeile key={trade.id} trade={trade} />
      ))}
    </div>
  );
}
