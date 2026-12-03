export interface Instrument {
  isin: string;
  yahoo: string;
  name: string;
  boerse: "xetra" | "us";
  waehrung: string;
}

export interface InstrumentMitZeitzone extends Instrument {
  zeitzone: string;
}

export interface Kerze {
  t: number;
  tag: string;
  o: number;
  h: number;
  l: number;
  c: number;
  v: number;
}

export interface ChartAntwort {
  instrument: InstrumentMitZeitzone;
  zeitraum: string;
  waehrung: string;
  fx: number | null;
  fx_anzeige: string | null;
  stand: number;
  veraltet: boolean;
  kerzen: Kerze[];
  ebenen: null;
  fusszeile: string;
}

export interface SucheAntwort {
  treffer: Instrument[];
}

export interface WatchlistAntwort {
  eintraege: Instrument[];
}

export interface StatusAntwort {
  version: string;
  zeit: number;
  ls_handelszeit: boolean;
  quellen: Record<string, { gesperrt_bis: number | null }>;
  journal_gefunden: boolean;
}

export type Zeitraum = "5m" | "15m" | "1d" | "1w";
