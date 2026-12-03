import type { ISeriesApi } from "lightweight-charts";
import type { StrategieSignal } from "../../api/typen";

export function strategieMarker(
  series: ISeriesApi<"Candlestick">,
  signale: StrategieSignal[],
): void {
  if (!signale || signale.length === 0) {
    series.setMarkers([]);
    return;
  }

  const marker = signale.map((sig) => ({
    time: sig.t as unknown as import("lightweight-charts").Time,
    position: sig.richtung === "hoch" ? ("belowBar" as const) : ("aboveBar" as const),
    color: sig.richtung === "hoch" ? "#10b981" : "#ef4444",
    shape: sig.richtung === "hoch" ? ("arrowUp" as const) : ("arrowDown" as const),
    text: sig.text,
  }));

  series.setMarkers(marker);
}
