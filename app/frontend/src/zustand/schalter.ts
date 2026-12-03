import type { Zeitraum } from "../api/typen";

const SCHLUESSEL = "chartapp.schalter.v1";

export interface Schalter {
  zeitraum: Zeitraum;
  isin: string;
  ebenen: {
    volumen: boolean;
    ma: boolean;
    bollinger: boolean;
    rsi: boolean;
    zonen: boolean;
    trendlinien: boolean;
    donchian: boolean;
    eroeffnung: boolean;
    stop: boolean;
    journal: boolean;
    strategie: boolean;
    atr_aus_zeitraum: boolean;
  };
  strategie: string;
  zeitzone: "boerse" | "berlin";
}

const STANDARD: Schalter = {
  zeitraum: "1d",
  isin: "DE0007164600",
  ebenen: {
    volumen: true,
    ma: true,
    bollinger: false,
    rsi: true,
    zonen: true,
    trendlinien: false,
    donchian: false,
    eroeffnung: true,
    stop: true,
    journal: true,
    strategie: false,
    atr_aus_zeitraum: false,
  },
  strategie: "ausbruch20",
  zeitzone: "boerse",
};

export function laden(): Schalter {
  try {
    const roh = localStorage.getItem(SCHLUESSEL);
    if (!roh) return { ...STANDARD };
    const parsed = JSON.parse(roh);
    // Merge with defaults for forward compatibility
    return { ...STANDARD, ...parsed, ebenen: { ...STANDARD.ebenen, ...parsed.ebenen } };
  } catch {
    return { ...STANDARD };
  }
}

export function speichern(s: Schalter): void {
  try {
    localStorage.setItem(SCHLUESSEL, JSON.stringify(s));
  } catch {
    // ignore storage errors (private window, full storage)
  }
}
