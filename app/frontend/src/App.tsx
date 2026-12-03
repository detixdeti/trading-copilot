import { useState, useEffect, useCallback } from "react";
import type { ChartAntwort, Instrument, JournalLinie, Alarm } from "./api/typen";
import { chart as chartLaden, watchlistLaden, watchlistSpeichern, journalLaden } from "./api/client";
import { useLiveKurs } from "./api/live";
import { laden as schalterLaden, speichern as schalterSpeichern } from "./zustand/schalter";
import type { Schalter } from "./zustand/schalter";
import ChartBereich from "./chart/ChartBereich";
import Suche from "./komponenten/Suche";
import Watchlist from "./komponenten/Watchlist";
import ZeitraumWahl from "./komponenten/ZeitraumWahl";
import KursKopf from "./komponenten/KursKopf";
import Fusszeile from "./komponenten/Fusszeile";
import EbenenSchalter from "./komponenten/EbenenSchalter";
import JournalBox from "./komponenten/JournalBox";
import IdeenBox from "./komponenten/IdeenBox";
import StrategiePanel from "./komponenten/StrategiePanel";
import AlarmBanner from "./komponenten/AlarmBanner";
import { verarbeiteAlarme } from "./alarme/benachrichtigung";
import type { Zeitraum } from "./api/typen";

type SidebarTab = "watchlist" | "ebenen";
type ContentTab = "chart" | "trades" | "ideen" | "strategie";

export default function App() {
  const [schalter, setSchalter] = useState<Schalter>(schalterLaden);
  const [watchlist, setWatchlist] = useState<Instrument[]>([]);
  const [chartDaten, setChartDaten] = useState<ChartAntwort | null>(null);
  const [laden, setLaden] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);
  const [sidebarTab, setSidebarTab] = useState<SidebarTab>("watchlist");
  const [contentTab, setContentTab] = useState<ContentTab>("chart");
  const [journalLinien, setJournalLinien] = useState<JournalLinie[]>([]);
  const [alarme, setAlarme] = useState<Alarm[]>([]);

  const watchlistIsins = watchlist.map((e) => e.isin);

  const handleAlarme = useCallback((neuAlarme: Alarm[]) => {
    verarbeiteAlarme(neuAlarme, (alarm) => {
      setAlarme((prev) => [...prev, alarm]);
    });
  }, []);

  const liveKurse = useLiveKurs(watchlistIsins, handleAlarme);
  const aktiverLiveKurs = schalter.isin ? (liveKurse.get(schalter.isin) ?? null) : null;

  useEffect(() => {
    schalterSpeichern(schalter);
  }, [schalter]);

  useEffect(() => {
    watchlistLaden()
      .then((r) => setWatchlist(r.eintraege))
      .catch(() => {});
  }, []);

  const chartNeuLaden = useCallback(
    async (isin: string, zeitraum: Zeitraum, atrAusZeitraum: boolean) => {
      if (!isin) return;
      setLaden(true);
      setFehler(null);
      try {
        const daten = await chartLaden(isin, zeitraum, atrAusZeitraum);
        setChartDaten(daten);
      } catch (e) {
        setFehler(e instanceof Error ? e.message : "Fehler beim Laden");
      } finally {
        setLaden(false);
      }
    },
    [],
  );

  useEffect(() => {
    if (schalter.isin) {
      chartNeuLaden(schalter.isin, schalter.zeitraum, schalter.ebenen.atr_aus_zeitraum);
    }
  }, [schalter.isin, schalter.zeitraum, schalter.ebenen.atr_aus_zeitraum, chartNeuLaden]);

  // Load journal lines for chart overlay
  useEffect(() => {
    if (!schalter.isin) {
      setJournalLinien([]);
      return;
    }
    journalLaden(schalter.isin)
      .then((r) => {
        const alleLinien: JournalLinie[] = r.trades.flatMap((t) => t.linien);
        setJournalLinien(alleLinien);
      })
      .catch(() => setJournalLinien([]));
  }, [schalter.isin]);

  async function instrumentWaehlen(inst: Instrument) {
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
      <AlarmBanner alarme={alarme} />
      {/* Sidebar */}
      <aside className="w-full md:w-56 shrink-0 bg-slate-900 border-b md:border-b-0 md:border-r border-slate-800 flex flex-col">
        <div className="p-3 border-b border-slate-800">
          <h1 className="text-sm font-bold text-blue-400 tracking-wide">Trading Copilot</h1>
        </div>

        <div className="p-3 border-b border-slate-800">
          <Suche onWahl={instrumentWaehlen} />
        </div>

        {/* Sidebar Tab-Leiste */}
        <div className="flex border-b border-slate-800">
          {(["watchlist", "ebenen"] as SidebarTab[]).map((tab) => (
            <button
              key={tab}
              onClick={() => setSidebarTab(tab)}
              className={`flex-1 py-2 text-xs font-medium transition-colors ${
                sidebarTab === tab
                  ? "text-blue-400 border-b-2 border-blue-500"
                  : "text-slate-500 hover:text-slate-300"
              }`}
            >
              {tab === "watchlist" ? "Watchlist" : "Ebenen"}
            </button>
          ))}
        </div>

        <div className="flex-1 overflow-y-auto">
          {sidebarTab === "watchlist" ? (
            <div className="px-2 py-2">
              <Watchlist
                eintraege={watchlist}
                aktiveIsin={schalter.isin}
                onWahl={(isin) => setSchalter((s) => ({ ...s, isin }))}
                onEntfernen={entfernen}
              />
            </div>
          ) : (
            <EbenenSchalter schalter={schalter} onChange={setSchalter} />
          )}
        </div>
      </aside>

      {/* Hauptbereich */}
      <main className="flex-1 flex flex-col min-w-0 p-3 gap-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <KursKopf daten={chartDaten} laden={laden} livePreis={aktiverLiveKurs} />
          <ZeitraumWahl
            aktiv={schalter.zeitraum}
            onChange={(z) => setSchalter((s) => ({ ...s, zeitraum: z }))}
          />
        </div>

        {/* Content Tab-Leiste */}
        <div className="flex border-b border-slate-800 -mx-0">
          {(["chart", "trades", "ideen", "strategie"] as ContentTab[]).map((tab) => (
            <button
              key={tab}
              onClick={() => setContentTab(tab)}
              className={`px-4 py-1.5 text-xs font-medium transition-colors ${
                contentTab === tab
                  ? "text-blue-400 border-b-2 border-blue-500"
                  : "text-slate-500 hover:text-slate-300"
              }`}
            >
              {tab === "chart"
                ? "Chart"
                : tab === "trades"
                ? "Trades"
                : tab === "ideen"
                ? "Ideen"
                : "Strategie"}
            </button>
          ))}
        </div>

        {fehler && (
          <div className="bg-red-900/40 border border-red-700 rounded px-3 py-2 text-sm text-red-300">
            {fehler}
          </div>
        )}

        <div className="flex-1">
          {contentTab === "chart" && (
            <ChartBereich
              daten={chartDaten}
              schalter={schalter}
              journalLinien={journalLinien}
            />
          )}
          {contentTab === "trades" && schalter.isin && (
            <div className="max-w-lg">
              <JournalBox isin={schalter.isin} livePreis={aktiverLiveKurs} />
            </div>
          )}
          {contentTab === "ideen" && schalter.isin && (
            <div className="max-w-lg">
              <IdeenBox isin={schalter.isin} />
            </div>
          )}
          {contentTab === "strategie" && schalter.isin && (
            <StrategiePanel
              isin={schalter.isin}
              aktiveName={schalter.strategie}
              onNameChange={(name) => setSchalter((s) => ({ ...s, strategie: name }))}
            />
          )}
          {!schalter.isin && contentTab !== "chart" && (
            <p className="text-slate-500 text-sm py-8 text-center">
              Kein Instrument gewählt
            </p>
          )}
        </div>

        <Fusszeile text={chartDaten?.fusszeile ?? null} />
      </main>
    </div>
  );
}
