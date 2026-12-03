import { LineSeries } from "lightweight-charts";
import type { IChartApi, ISeriesApi, Time } from "lightweight-charts";
import type { DonchianEbene, Kerze } from "../../api/typen";

export function zeichneDonchian(
  chart: IChartApi,
  kerzen: Kerze[],
  don: DonchianEbene,
): ISeriesApi<"Line">[] {
  return [don.oben, don.unten].map((werte) => {
    const serie = chart.addSeries(LineSeries, {
      color: "#0ea5e9",
      lineWidth: 1,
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
