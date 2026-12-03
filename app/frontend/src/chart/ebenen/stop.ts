import { LineSeries, LineStyle } from "lightweight-charts";
import type { IChartApi, ISeriesApi, Time } from "lightweight-charts";
import type { StopEbene, Kerze } from "../../api/typen";

export function zeichneStop(
  chart: IChartApi,
  kerzen: Kerze[],
  stop: StopEbene,
): ISeriesApi<"Line">[] {
  if (!kerzen.length) return [];

  const serie = chart.addSeries(LineSeries, {
    color: "#ef4444",
    lineWidth: 1,
    lineStyle: LineStyle.Dashed,
    priceLineVisible: false,
    lastValueVisible: true,
    title: "Stop",
    crosshairMarkerVisible: false,
  });

  const t0 = kerzen[0].t as Time;
  const t1 = kerzen[kerzen.length - 1].t as Time;
  serie.setData([
    { time: t0, value: stop.preis },
    { time: t1, value: stop.preis },
  ]);

  return [serie];
}
