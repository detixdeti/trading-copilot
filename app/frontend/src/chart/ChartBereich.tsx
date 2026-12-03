import { useEffect, useRef } from "react";
import {
  createChart,
  CrosshairMode,
  CandlestickSeries,
  HistogramSeries,
  type IChartApi,
  type ISeriesApi,
  type CandlestickData,
  type HistogramData,
  type Time,
} from "lightweight-charts";
import type { ChartAntwort } from "../api/typen";
import type { Schalter } from "../zustand/schalter";
import { KERZEN_OPTIONEN, VOLUMEN_OPTIONEN, volumenFarbe } from "./ebenen/kerzen";

interface Props {
  daten: ChartAntwort | null;
  schalter: Schalter;
  hoehe?: number;
}

const CHART_OPTIONEN = {
  layout: {
    background: { color: "#0f172a" },
    textColor: "#94a3b8",
  },
  grid: {
    vertLines: { color: "#1e293b" },
    horzLines: { color: "#1e293b" },
  },
  crosshair: { mode: CrosshairMode.Normal },
  rightPriceScale: { borderColor: "#334155" },
  timeScale: { borderColor: "#334155", timeVisible: true },
};

export default function ChartBereich({ daten, schalter, hoehe = 480 }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const kerzenRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const volRef = useRef<ISeriesApi<"Histogram"> | null>(null);

  // Create chart once
  useEffect(() => {
    if (!containerRef.current) return;
    const chart = createChart(containerRef.current, {
      ...CHART_OPTIONEN,
      width: containerRef.current.clientWidth,
      height: hoehe,
    });
    chartRef.current = chart;

    const kerzeSerie = chart.addSeries(CandlestickSeries, KERZEN_OPTIONEN);
    kerzenRef.current = kerzeSerie;

    const volSerie = chart.addSeries(HistogramSeries, {
      ...VOLUMEN_OPTIONEN,
      color: "rgba(34,197,94,0.4)",
    });
    volRef.current = volSerie;

    chart.priceScale("vol").applyOptions({
      scaleMargins: { top: 0.8, bottom: 0 },
    });

    const ro = new ResizeObserver(() => {
      if (containerRef.current) {
        chart.applyOptions({ width: containerRef.current.clientWidth });
      }
    });
    ro.observe(containerRef.current);

    return () => {
      ro.disconnect();
      chart.remove();
      chartRef.current = null;
      kerzenRef.current = null;
      volRef.current = null;
    };
  }, [hoehe]);

  // Update data when daten changes
  useEffect(() => {
    if (!daten || !kerzenRef.current || !volRef.current) return;

    const kerzenDaten: CandlestickData<Time>[] = daten.kerzen.map((k) => ({
      time: k.t as Time,
      open: k.o,
      high: k.h,
      low: k.l,
      close: k.c,
    }));

    const volDaten: HistogramData<Time>[] = daten.kerzen.map((k) => ({
      time: k.t as Time,
      value: k.v,
      color: volumenFarbe(k.o, k.c),
    }));

    kerzenRef.current.setData(kerzenDaten);

    if (schalter.ebenen.volumen) {
      volRef.current.setData(volDaten);
    } else {
      volRef.current.setData([]);
    }

    chartRef.current?.timeScale().fitContent();
  }, [daten, schalter.ebenen.volumen]);

  if (!daten) {
    return (
      <div
        className="flex items-center justify-center bg-slate-900 rounded"
        style={{ height: hoehe }}
      >
        <span className="text-slate-500 text-sm">Kein Instrument gewählt</span>
      </div>
    );
  }

  return <div ref={containerRef} className="w-full rounded overflow-hidden" style={{ height: hoehe }} />;
}
