import { LineSeries } from "lightweight-charts";
import type { IChartApi, ISeriesApi, Time } from "lightweight-charts";
import type { MaEbene, Kerze } from "../../api/typen";

const MA_FARBEN: Record<"20" | "50" | "200", string> = {
  "20": "#3b82f6",
  "50": "#f59e0b",
  "200": "#a855f7",
};

export function zeichneGleitend(
  chart: IChartApi,
  kerzen: Kerze[],
  ma: MaEbene,
): ISeriesApi<"Line">[] {
  const reihen: ISeriesApi<"Line">[] = [];

  for (const key of ["20", "50", "200"] as const) {
    const serie = chart.addSeries(LineSeries, {
      color: MA_FARBEN[key],
      lineWidth: 1,
      priceLineVisible: false,
      lastValueVisible: false,
      crosshairMarkerVisible: false,
    });
    serie.setData(
      kerzen
        .map((k, i) => {
          const v = ma[key][i];
          return v != null ? { time: k.t as Time, value: v } : null;
        })
        .filter((x): x is { time: Time; value: number } => x !== null),
    );
    reihen.push(serie);
  }

  return reihen;
}
