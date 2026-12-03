import type { ChartAntwort } from "../api/typen";
import type { LiveKursEvent } from "../api/live";

interface Props {
  daten: ChartAntwort | null;
  laden: boolean;
  livePreis?: LiveKursEvent | null;
}

function preisFormat(wert: number, dezimal = 2): string {
  return new Intl.NumberFormat("de-DE", {
    minimumFractionDigits: dezimal,
    maximumFractionDigits: dezimal,
  }).format(wert);
}

function zeitVorX(ts: number): string {
  const sekunden = Math.floor(Date.now() / 1000 - ts);
  if (sekunden < 60) return `vor ${sekunden} s`;
  return `vor ${Math.floor(sekunden / 60)} min`;
}

export default function KursKopf({ daten, laden, livePreis }: Props) {
  if (!daten && !laden) return null;

  if (laden && !daten) {
    return (
      <div className="flex items-center gap-3 px-1 py-2 animate-pulse">
        <div className="h-5 w-32 bg-slate-700 rounded" />
        <div className="h-5 w-20 bg-slate-700 rounded" />
      </div>
    );
  }

  if (!daten) return null;

  const { instrument, kerzen, veraltet, fx_anzeige } = daten;
  const letzteKerze = kerzen[kerzen.length - 1];
  if (!letzteKerze) return null;

  const anzeigPreis = livePreis ? livePreis.preis : letzteKerze.c;
  const vortag = livePreis?.vortag ?? letzteKerze.o;
  const delta = anzeigPreis - vortag;
  const deltaProzent = vortag > 0 ? (delta / vortag) * 100 : 0;
  const positiv = delta >= 0;
  const isVeraltet = livePreis ? livePreis.veraltet : veraltet;

  return (
    <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1 px-1 py-2">
      <span className="font-semibold text-slate-100">{instrument.name}</span>
      <span className="text-slate-400 text-sm">{instrument.yahoo}</span>
      <span className="text-xl font-bold text-slate-50 tabular-nums">
        {positiv ? "▲" : "▼"}{" "}
        <span className={positiv ? "text-green-400" : "text-red-400"}>
          {preisFormat(anzeigPreis)}
        </span>{" "}
        <span className="text-sm text-slate-400">{daten.waehrung}</span>
      </span>
      <span className={`text-sm font-medium tabular-nums ${positiv ? "text-green-400" : "text-red-400"}`}>
        {positiv ? "+" : ""}{preisFormat(delta)} ({positiv ? "+" : ""}{preisFormat(deltaProzent, 2)} %)
      </span>
      {livePreis && (
        <span className="text-xs text-slate-500">{zeitVorX(livePreis.zeit)}</span>
      )}
      {fx_anzeige && (
        <span className="text-xs text-slate-500">{fx_anzeige}</span>
      )}
      {isVeraltet && (
        <span className="text-xs text-amber-400 ml-auto">⚠ veraltet</span>
      )}
    </div>
  );
}
