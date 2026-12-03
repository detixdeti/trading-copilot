import { LineSeries, LineStyle } from "lightweight-charts";
import type { IChartApi, ISeriesApi, Time } from "lightweight-charts";
import type { Zone, Kerze } from "../../api/typen";

const ZONEN_FARBE: Record<Zone["art"], string> = {
  unterstuetzung: "#22c55e",
  widerstand: "#ef4444",
  im_kurs: "#f59e0b",
};

export function zeichneZonen(
  chart: IChartApi,
  kerzen: Kerze[],
  zonen: Zone[],
): ISeriesApi<"Line">[] {
  if (!kerzen.length || !zonen.length) return [];

  const t0 = kerzen[0].t as Time;
  const t1 = kerzen[kerzen.length - 1].t as Time;
  const reihen: ISeriesApi<"Line">[] = [];

  for (const zone of zonen) {
    const farbe = ZONEN_FARBE[zone.art];
    const mitte = (zone.von + zone.bis) / 2;

    const serie = chart.addSeries(LineSeries, {
      color: farbe,
      lineWidth: 1,
      lineStyle: LineStyle.Dashed,
      priceLineVisible: false,
      lastValueVisible: false,
      crosshairMarkerVisible: false,
    });
    serie.setData([
      { time: t0, value: mitte },
      { time: t1, value: mitte },
    ]);
    reihen.push(serie);
  }

  return reihen;
}
