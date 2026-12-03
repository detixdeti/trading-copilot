import type { CandlestickSeriesOptions, HistogramSeriesOptions } from "lightweight-charts";

export const KERZEN_OPTIONEN: Partial<CandlestickSeriesOptions> = {
  upColor: "#22c55e",
  downColor: "#ef4444",
  borderUpColor: "#22c55e",
  borderDownColor: "#ef4444",
  wickUpColor: "#22c55e",
  wickDownColor: "#ef4444",
};

export const VOLUMEN_OPTIONEN: Partial<HistogramSeriesOptions> = {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  priceFormat: { type: "volume" } as any,
  priceScaleId: "vol",
};

export function volumenFarbe(o: number, c: number): string {
  return c >= o ? "rgba(34,197,94,0.4)" : "rgba(239,68,68,0.4)";
}
