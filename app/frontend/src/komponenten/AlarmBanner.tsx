import { useState, useEffect } from "react";
import type { Alarm } from "../api/typen";
import { stopTabBlink } from "../alarme/benachrichtigung";

interface Props {
  alarme: Alarm[];
}

export default function AlarmBanner({ alarme }: Props) {
  const [sichtbar, setSichtbar] = useState(false);
  const [letzter, setLetzter] = useState<Alarm | null>(null);

  useEffect(() => {
    if (alarme.length === 0) return;
    setLetzter(alarme[alarme.length - 1]);
    setSichtbar(true);
    const timer = setTimeout(() => setSichtbar(false), 10_000);
    return () => clearTimeout(timer);
  }, [alarme]);

  if (!sichtbar || !letzter) return null;

  function schliessen() {
    setSichtbar(false);
    stopTabBlink();
  }

  return (
    <div
      role="alert"
      className="fixed top-3 left-1/2 -translate-x-1/2 z-50 w-full max-w-sm
                 bg-amber-900/95 border border-amber-500 rounded-lg shadow-xl
                 px-4 py-3 flex items-start gap-3"
    >
      <span className="text-amber-400 text-lg shrink-0">🔔</span>
      <div className="flex-1 min-w-0">
        <p className="text-amber-200 font-semibold text-sm truncate">{letzter.text}</p>
        <p className="text-amber-400 text-xs mt-0.5">
          {letzter.isin} · {new Date(letzter.t * 1000).toLocaleTimeString("de-DE")}
        </p>
      </div>
      <button
        onClick={schliessen}
        className="text-amber-500 hover:text-amber-200 text-lg leading-none shrink-0"
        aria-label="Schließen"
      >
        ×
      </button>
    </div>
  );
}
