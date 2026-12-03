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
  type LogicalRange,
} from "lightweight-charts";
import type { ChartAntwort } from "../api/typen";
import type { Schalter } from "../zustand/schalter";
import { KERZEN_OPTIONEN, VOLUMEN_OPTIONEN, volumenFarbe } from "./ebenen/kerzen";
import { zeichneGleitend } from "./ebenen/gleitend";
import { zeichneBollinger } from "./ebenen/bollinger";
import { zeichneDonchian } from "./ebenen/donchian";
import { zeichneTrendlinien } from "./ebenen/trendlinien";
import { zeichneZonen } from "./ebenen/zonen";
import { zeichneEroeffnung } from "./ebenen/eroeffnung";
import { zeichneStop } from "./ebenen/stop";
import { zeichneJournalLinien } from "./ebenen/journal";
import { erstelleRsiChart, aktualisiereRsi } from "./ebenen/rsi";
import type { JournalLinie } from "../api/typen";

interface Props {
  daten: ChartAntwort | null;
  schalter: Schalter;
  journalLinien?: JournalLinie[];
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

export default function ChartBereich({ daten, schalter, journalLinien, hoehe = 480 }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const rsiContainerRef = useRef<HTMLDivElement>(null);

  const chartRef = useRef<IChartApi | null>(null);
  const rsiChartRef = useRef<IChartApi | null>(null);

  const kerzenRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const volRef = useRef<ISeriesApi<"Histogram"> | null>(null);
  const rsiSerieRef = useRef<ISeriesApi<"Line"> | null>(null);

  const overlaySerien = useRef<ISeriesApi<"Line">[]>([]);

  // Create main chart once
  useEffect(() => {
    if (!containerRef.current) return;

    const chart = createChart(containerRef.current, {
      ...CHART_OPTIONEN,
      width: containerRef.current.clientWidth,
      height: containerRef.current.clientHeight,
    });
    chartRef.current = chart;

    const kerzeSerie = chart.addSeries(CandlestickSeries, KERZEN_OPTIONEN);
    kerzenRef.current = kerzeSerie;

    const volSerie = chart.addSeries(HistogramSeries, {
      ...VOLUMEN_OPTIONEN,
      color: "rgba(34,197,94,0.4)",
    });
    volRef.current = volSerie;
    chart.priceScale("vol").applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });

    // Sync RSI on pan/zoom
    chart.timeScale().subscribeVisibleLogicalRangeChange((range: LogicalRange | null) => {
      if (range && rsiChartRef.current) {
        rsiChartRef.current.timeScale().setVisibleLogicalRange(range);
      }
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
  }, []);

  // Create / destroy RSI sub-chart when toggled
  useEffect(() => {
    if (!schalter.ebenen.rsi || !rsiContainerRef.current) return;

    const { chart: rsiChart, serie: rsiSerie } = erstelleRsiChart(rsiContainerRef.current);
    rsiChartRef.current = rsiChart;
    rsiSerieRef.current = rsiSerie;

    const ro = new ResizeObserver(() => {
      if (rsiContainerRef.current) {
        rsiChart.applyOptions({ width: rsiContainerRef.current.clientWidth });
      }
    });
    ro.observe(rsiContainerRef.current);

    return () => {
      ro.disconnect();
      rsiChart.remove();
      rsiChartRef.current = null;
      rsiSerieRef.current = null;
    };
  }, [schalter.ebenen.rsi]);

  // Update data and overlays
  useEffect(() => {
    if (!daten || !kerzenRef.current || !volRef.current || !chartRef.current) return;

    const chart = chartRef.current;
    const { kerzen, ebenen } = daten;

    // Candles
    kerzenRef.current.setData(
      kerzen.map((k): CandlestickData<Time> => ({
        time: k.t as Time,
        open: k.o,
        high: k.h,
        low: k.l,
        close: k.c,
      })),
    );

    // Volume
    volRef.current.setData(
      schalter.ebenen.volumen
        ? kerzen.map((k): HistogramData<Time> => ({
            time: k.t as Time,
            value: k.v,
            color: volumenFarbe(k.o, k.c),
          }))
        : [],
    );

    // Remove old overlay series
    for (const s of overlaySerien.current) {
      chart.removeSeries(s);
    }
    overlaySerien.current = [];

    // Draw active overlays
    if (ebenen) {
      if (schalter.ebenen.ma) {
        overlaySerien.current.push(...zeichneGleitend(chart, kerzen, ebenen.ma));
      }
      if (schalter.ebenen.bollinger) {
        overlaySerien.current.push(...zeichneBollinger(chart, kerzen, ebenen.bollinger));
      }
      if (schalter.ebenen.donchian) {
        overlaySerien.current.push(...zeichneDonchian(chart, kerzen, ebenen.donchian));
      }
      if (schalter.ebenen.trendlinien) {
        overlaySerien.current.push(...zeichneTrendlinien(chart, ebenen.trendlinien));
      }
      if (schalter.ebenen.zonen) {
        overlaySerien.current.push(...zeichneZonen(chart, kerzen, ebenen.zonen));
      }
      if (schalter.ebenen.eroeffnung && ebenen.eroeffnung) {
        overlaySerien.current.push(...zeichneEroeffnung(chart, kerzen, ebenen.eroeffnung));
      }
      if (schalter.ebenen.stop && ebenen.stop) {
        overlaySerien.current.push(...zeichneStop(chart, kerzen, ebenen.stop));
      }
    }

    if (journalLinien && journalLinien.length > 0) {
      overlaySerien.current.push(...zeichneJournalLinien(chart, kerzen, journalLinien));
    }

    chart.timeScale().fitContent();

    // RSI
    if (rsiSerieRef.current && ebenen?.rsi) {
      aktualisiereRsi(rsiSerieRef.current, kerzen, ebenen.rsi);
      rsiChartRef.current?.timeScale().fitContent();
      const range = chart.timeScale().getVisibleLogicalRange();
      if (range && rsiChartRef.current) {
        rsiChartRef.current.timeScale().setVisibleLogicalRange(range);
      }
    }
  }, [daten, schalter.ebenen, journalLinien]);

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

  const hauptHoehe = schalter.ebenen.rsi ? hoehe - 108 : hoehe;

  return (
    <div className="flex flex-col w-full">
      <div
        ref={containerRef}
        className="w-full rounded overflow-hidden"
        style={{ height: hauptHoehe }}
      />
      {schalter.ebenen.rsi && (
        <div
          ref={rsiContainerRef}
          className="w-full rounded overflow-hidden mt-1"
          style={{ height: 100 }}
        />
      )}
    </div>
  );
}
