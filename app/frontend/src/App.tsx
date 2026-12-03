import { useState, useEffect, useCallback } from "react";
import type { ChartAntwort, Instrument } from "./api/typen";
import { chart as chartLaden, watchlistLaden, watchlistSpeichern } from "./api/client";
import { laden as schalterLaden, speichern as schalterSpeichern } from "./zustand/schalter";
import type { Schalter } from "./zustand/schalter";
import ChartBereich from "./chart/ChartBereich";
import Suche from "./komponenten/Suche";
import Watchlist from "./komponenten/Watchlist";
import ZeitraumWahl from "./komponenten/ZeitraumWahl";
import KursKopf from "./komponenten/KursKopf";
import Fusszeile from "./komponenten/Fusszeile";
import type { Zeitraum } from "./api/typen";

export default function App() {
  const [schalter, setSchalter] = useState<Schalter>(schalterLaden);
  const [watchlist, setWatchlist] = useState<Instrument[]>([]);
  const [chartDaten, setChartDaten] = useState<ChartAntwort | null>(null);
  const [laden, setLaden] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);

  // Persist schalter
  useEffect(() => {
    schalterSpeichern(schalter);
  }, [schalter]);

  // Load watchlist on mount
  useEffect(() => {
    watchlistLaden()
      .then((r) => setWatchlist(r.eintraege))
      .catch(() => {});
  }, []);

  // Load chart when isin or zeitraum changes
  const chartNeuLaden = useCallback(async (isin: string, zeitraum: Zeitraum) => {
    if (!isin) return;
    setLaden(true);
    setFehler(null);
    try {
      const daten = await chartLaden(isin, zeitraum);
      setChartDaten(daten);
    } catch (e) {
      setFehler(e instanceof Error ? e.message : "Fehler beim Laden");
    } finally {
      setLaden(false);
    }
  }, []);

  useEffect(() => {
    if (schalter.isin) {
      chartNeuLaden(schalter.isin, schalter.zeitraum);
    }
  }, [schalter.isin, schalter.zeitraum, chartNeuLaden]);

  async function instrumentWaehlen(inst: Instrument) {
    // Add to watchlist if not already in it
    const bereitsVorhanden = watchlist.some((e) => e.isin === inst.isin);
    let neueWatchlist = watchlist;
    if (!bereitsVorhanden) {
      neueWatchlist = [...watchlist, inst];
      setWatchlist(neueWatchlist);
      try {
        await watchlistSpeichern(neueWatchlist.map((e) => e.isin));
      } catch {
        // silent
      }
    }
    setSchalter((s) => ({ ...s, isin: inst.isin }));
  }

  async function entfernen(isin: string) {
    const neueWatchlist = watchlist.filter((e) => e.isin !== isin);
    setWatchlist(neueWatchlist);
    try {
      await watchlistSpeichern(neueWatchlist.map((e) => e.isin));
    } catch {
      // silent
    }
    if (schalter.isin === isin) {
      const naechste = neueWatchlist[0];
      setSchalter((s) => ({ ...s, isin: naechste?.isin ?? "" }));
    }
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col md:flex-row">
      {/* Sidebar */}
      <aside className="w-full md:w-56 shrink-0 bg-slate-900 border-b md:border-b-0 md:border-r border-slate-800 flex flex-col">
        <div className="p-3 border-b border-slate-800">
          <h1 className="text-sm font-bold text-blue-400 tracking-wide">Trading Copilot</h1>
        </div>
        <div className="p-3">
          <Suche onWahl={instrumentWaehlen} />
        </div>
        <div className="flex-1 overflow-y-auto px-2 pb-2">
          <Watchlist
            eintraege={watchlist}
            aktiveIsin={schalter.isin}
            onWahl={(isin) => setSchalter((s) => ({ ...s, isin }))}
            onEntfernen={entfernen}
          />
        </div>
      </aside>

      {/* Main area */}
      <main className="flex-1 flex flex-col min-w-0 p-3 gap-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <KursKopf daten={chartDaten} laden={laden} />
          <ZeitraumWahl
            aktiv={schalter.zeitraum}
            onChange={(z) => setSchalter((s) => ({ ...s, zeitraum: z }))}
          />
        </div>

        {fehler && (
          <div className="bg-red-900/40 border border-red-700 rounded px-3 py-2 text-sm text-red-300">
            {fehler}
          </div>
        )}

        <div className="flex-1">
          <ChartBereich daten={chartDaten} schalter={schalter} />
        </div>

        <Fusszeile text={chartDaten?.fusszeile ?? null} />
      </main>
    </div>
  );
}
