import { LineSeries } from "lightweight-charts";
import type { IChartApi, ISeriesApi, Time } from "lightweight-charts";
import type { Trendlinie } from "../../api/typen";

export function zeichneTrendlinien(
  chart: IChartApi,
  trendlinien: Trendlinie[],
): ISeriesApi<"Line">[] {
  return trendlinien.map((tl) => {
    const serie = chart.addSeries(LineSeries, {
      color: tl.art === "aufwaerts" ? "#22c55e" : "#ef4444",
      lineWidth: 1,
      priceLineVisible: false,
      lastValueVisible: false,
      crosshairMarkerVisible: false,
    });
    serie.setData([
      { time: tl.von.t as Time, value: tl.von.preis },
      { time: tl.bis.t as Time, value: tl.bis.preis },
    ]);
    return serie;
  });
}
