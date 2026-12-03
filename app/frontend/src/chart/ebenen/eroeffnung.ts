import { LineSeries, LineStyle } from "lightweight-charts";
import type { IChartApi, ISeriesApi, Time } from "lightweight-charts";
import type { OrbTag, Kerze } from "../../api/typen";

export function zeichneEroeffnung(
  chart: IChartApi,
  kerzen: Kerze[],
  orb: OrbTag[],
): ISeriesApi<"Line">[] {
  if (!kerzen.length || !orb.length) return [];

  const reihen: ISeriesApi<"Line">[] = [];

  for (const tag of orb) {
    const tagesKerzen = kerzen.filter((k) => k.tag === tag.tag);
    if (!tagesKerzen.length) continue;

    const t0 = tagesKerzen[0].t as Time;
    const t1 = tagesKerzen[tagesKerzen.length - 1].t as Time;

    const linien = [
      { preis: tag.hoch, farbe: "#22c55e", lineStyle: LineStyle.Solid },
      { preis: tag.tief, farbe: "#ef4444", lineStyle: LineStyle.Solid },
      { preis: tag.mitte, farbe: "#f59e0b", lineStyle: LineStyle.Dashed },
    ];

    for (const { preis, farbe, lineStyle } of linien) {
      const serie = chart.addSeries(LineSeries, {
        color: farbe,
        lineWidth: 1,
        lineStyle,
        priceLineVisible: false,
        lastValueVisible: false,
        crosshairMarkerVisible: false,
      });
      serie.setData([
        { time: t0, value: preis },
        { time: t1, value: preis },
      ]);
      reihen.push(serie);
    }
  }

  return reihen;
}
