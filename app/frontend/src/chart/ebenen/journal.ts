import { LineSeries, LineStyle } from "lightweight-charts";
import type { IChartApi, ISeriesApi, Time } from "lightweight-charts";
import type { JournalLinie, Kerze } from "../../api/typen";

const FARBEN: Record<string, string> = {
  einstieg: "#60a5fa",
  stop: "#ef4444",
  ziel: "#4ade80",
  ko: "#f97316",
};

function farbeArt(art: string): string {
  for (const [schluessel, farbe] of Object.entries(FARBEN)) {
    if (art.toLowerCase().includes(schluessel)) return farbe;
  }
  return "#94a3b8";
}

export function zeichneJournalLinien(
  chart: IChartApi,
  kerzen: Kerze[],
  linien: JournalLinie[],
): ISeriesApi<"Line">[] {
  if (!kerzen.length || !linien.length) return [];

  const t0 = kerzen[0].t as Time;
  const t1 = kerzen[kerzen.length - 1].t as Time;

  return linien.map((linie) => {
    const serie = chart.addSeries(LineSeries, {
      color: farbeArt(linie.art),
      lineWidth: 1,
      lineStyle: LineStyle.Dotted,
      priceLineVisible: false,
      lastValueVisible: true,
      title: linie.text,
      crosshairMarkerVisible: false,
    });
    serie.setData([
      { time: t0, value: linie.preis },
      { time: t1, value: linie.preis },
    ]);
    return serie;
  });
}
