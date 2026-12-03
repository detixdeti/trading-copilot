import { useState, useEffect, useRef } from "react";
import type { Alarm } from "./typen";

export interface LiveKursEvent {
  isin: string;
  preis: number;
  zeit: number;
  vortag: number | null;
  aenderung_prozent: number | null;
  quelle: string;
  veraltet: boolean;
}

export interface LiveErgebnis {
  kurse: Map<string, LiveKursEvent>;
  neueAlarme: Alarm[];
}

export function useLiveKurs(
  isins: string[],
  onAlarm?: (alarme: Alarm[]) => void,
): Map<string, LiveKursEvent> {
  const [kurse, setKurse] = useState<Map<string, LiveKursEvent>>(new Map());
  const esRef = useRef<EventSource | null>(null);
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const reconnectDelay = useRef(2000);
  const onAlarmRef = useRef(onAlarm);
  onAlarmRef.current = onAlarm;

  useEffect(() => {
    if (isins.length === 0) {
      esRef.current?.close();
      esRef.current = null;
      return;
    }

    const url = `/api/live?isins=${isins.map(encodeURIComponent).join(",")}`;

    function verbinden() {
      esRef.current?.close();
      const es = new EventSource(url);
      esRef.current = es;

      es.addEventListener("kurs", (e) => {
        try {
          const daten: LiveKursEvent = JSON.parse(e.data);
          reconnectDelay.current = 2000;
          setKurse((prev) => {
            const neu = new Map(prev);
            neu.set(daten.isin, daten);
            return neu;
          });
        } catch {
          // ignore parse error
        }
      });

      es.addEventListener("alarm", (e) => {
        try {
          const alarme: Alarm[] = JSON.parse(e.data);
          if (alarme.length > 0) onAlarmRef.current?.(alarme);
        } catch {
          // ignore
        }
      });

      es.onerror = () => {
        es.close();
        esRef.current = null;
        reconnectTimer.current = setTimeout(() => {
          reconnectDelay.current = Math.min(reconnectDelay.current * 2, 30_000);
          verbinden();
        }, reconnectDelay.current);
      };
    }

    verbinden();

    return () => {
      esRef.current?.close();
      esRef.current = null;
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
    };
  }, [isins.join(",")]); // eslint-disable-line react-hooks/exhaustive-deps

  return kurse;
}
