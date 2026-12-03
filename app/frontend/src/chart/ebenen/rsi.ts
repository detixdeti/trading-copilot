import { createChart, LineSeries, LineStyle, CrosshairMode } from "lightweight-charts";
import type { IChartApi, ISeriesApi, Time } from "lightweight-charts";
import type { RsiEbene, Kerze } from "../../api/typen";

const RSI_OPTIONEN = {
  layout: {
    background: { color: "#0f172a" },
    textColor: "#94a3b8",
  },
  grid: {
    vertLines: { color: "#1e293b" },
    horzLines: { color: "#1e293b" },
  },
  crosshair: { mode: CrosshairMode.Normal },
  rightPriceScale: {
    borderColor: "#334155",
    scaleMargins: { top: 0.05, bottom: 0.05 },
  },
  timeScale: { borderColor: "#334155", timeVisible: true, visible: false },
  handleScroll: false,
  handleScale: false,
};

export function erstelleRsiChart(
  container: HTMLDivElement,
): { chart: IChartApi; serie: ISeriesApi<"Line"> } {
  const chart = createChart(container, {
    ...RSI_OPTIONEN,
    width: container.clientWidth,
    height: container.clientHeight,
  });

  const serie = chart.addSeries(LineSeries, {
    color: "#a78bfa",
    lineWidth: 1,
    priceLineVisible: false,
    lastValueVisible: false,
    crosshairMarkerVisible: false,
    autoscaleInfoProvider: () => ({
      priceRange: { minValue: 0, maxValue: 100 },
      margins: { above: 0.1, below: 0.1 },
    }),
  });

  serie.createPriceLine({ price: 70, color: "#475569", lineStyle: LineStyle.Dashed, lineWidth: 1, axisLabelVisible: false });
  serie.createPriceLine({ price: 30, color: "#475569", lineStyle: LineStyle.Dashed, lineWidth: 1, axisLabelVisible: false });

  return { chart, serie };
}

export function aktualisiereRsi(
  serie: ISeriesApi<"Line">,
  kerzen: Kerze[],
  rsi: RsiEbene,
): void {
  serie.setData(
    kerzen
      .map((k, i) => {
        const v = rsi.werte[i];
        return v != null ? { time: k.t as Time, value: v } : null;
      })
      .filter((x): x is { time: Time; value: number } => x !== null),
  );
}
