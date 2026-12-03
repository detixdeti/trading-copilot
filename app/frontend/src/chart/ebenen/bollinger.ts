import { LineSeries, LineStyle } from "lightweight-charts";
import type { IChartApi, ISeriesApi, Time } from "lightweight-charts";
import type { BollingerEbene, Kerze } from "../../api/typen";

export function zeichneBollinger(
  chart: IChartApi,
  kerzen: Kerze[],
  boll: BollingerEbene,
): ISeriesApi<"Line">[] {
  const configs = [
    { werte: boll.mitte, farbe: "#64748b", lineStyle: LineStyle.Solid },
    { werte: boll.oben, farbe: "#94a3b8", lineStyle: LineStyle.Dashed },
    { werte: boll.unten, farbe: "#94a3b8", lineStyle: LineStyle.Dashed },
  ] as const;

  return configs.map(({ werte, farbe, lineStyle }) => {
    const serie = chart.addSeries(LineSeries, {
      color: farbe,
      lineWidth: 1,
      lineStyle,
      priceLineVisible: false,
      lastValueVisible: false,
      crosshairMarkerVisible: false,
    });
    serie.setData(
      kerzen
        .map((k, i) => {
          const v = werte[i];
          return v != null ? { time: k.t as Time, value: v } : null;
        })
        .filter((x): x is { time: Time; value: number } => x !== null),
    );
    return serie;
  });
}
