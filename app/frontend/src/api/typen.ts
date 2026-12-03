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

export interface MaKreuzung {
  t: number;
  art: "golden" | "death";
  text: string;
}

export interface MaEbene {
  "20": (number | null)[];
  "50": (number | null)[];
  "200": (number | null)[];
  kreuzungen: MaKreuzung[];
  hinweis: string | null;
}

export interface BollingerEbene {
  mitte: (number | null)[];
  oben: (number | null)[];
  unten: (number | null)[];
  hinweis: string | null;
}

export interface RsiEbene {
  werte: (number | null)[];
  hinweis: string | null;
}

export interface Zone {
  von: number;
  bis: number;
  art: "unterstuetzung" | "widerstand" | "im_kurs";
  beruehrungen: number;
  staerke: number;
}

export interface Trendlinie {
  art: "aufwaerts" | "abwaerts";
  von: { t: number; preis: number };
  bis: { t: number; preis: number };
  beruehrungen: number;
  gebrochen: boolean;
}

export interface DonchianAusbruch {
  t: number;
  richtung: "hoch" | "tief";
  text: string;
}

export interface DonchianEbene {
  oben: (number | null)[];
  unten: (number | null)[];
  laenge: number;
  einheit: string;
  ausbrueche: DonchianAusbruch[];
}

export interface OrbSignal {
  t: number;
  preis: number;
  richtung: string;
  text: string;
}

export interface OrbTag {
  tag: string;
  hoch: number;
  tief: number;
  mitte: number;
  status: string;
  signal: OrbSignal | null;
  quelle: string;
}

export interface StopEbene {
  preis: number;
  atr: number;
  faktor: number;
  basis: string;
  text: string;
}

export interface Ebenen {
  ma: MaEbene;
  bollinger: BollingerEbene;
  rsi: RsiEbene;
  zonen: Zone[];
  zonen_hinweis: string | null;
  trendlinien: Trendlinie[];
  donchian: DonchianEbene;
  eroeffnung: OrbTag[] | null;
  stop: StopEbene | null;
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
  ebenen: Ebenen | null;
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

// --- Journal ---
export interface JournalLinie {
  art: string;
  preis: number;
  text: string;
}

export interface JournalLivePnl {
  wert_stueck: number;
  gewinn_eur: number;
  gewinn_prozent: number;
  ko_abstand_prozent: number | null;
  geschaetzt: boolean;
  hinweis: string;
}

export interface JournalTrade {
  id: number;
  name: string;
  art: string;
  seite: string;
  isin: string;
  basiswert_isin: string | null;
  stueck_offen: number;
  kaufkurs: number;
  linien: JournalLinie[];
  hinweis?: string | null;
  live: JournalLivePnl | null;
}

export interface JournalAntwort {
  gefunden: boolean;
  trades: JournalTrade[];
}

// --- Ideen ---
export interface IdeenGrund {
  punkte: number;
  text: string;
}

export interface IdeenRueckblick {
  signale: number;
  treffer_prozent: number;
  schnitt_prozent: number;
  schlechtester_prozent: number;
  haltedauer_tage: number;
}

export interface IdeenSchlagzeile {
  titel: string;
  quelle: string;
  zeit: string;
  tags: string[];
}

export interface IdeenAntwort {
  symbol: string;
  stand: string;
  punkte: number;
  punkte_chart?: number;
  punkte_news?: number | null;
  urteil: string;
  gruende: IdeenGrund[];
  rueckblick: IdeenRueckblick;
  regel_stop: number | null;
  regel_ziel: number | null;
  ereignis_risiken: string[];
  schlagzeilen: IdeenSchlagzeile[];
  fusszeile: string;
}

// --- Strategie ---
export interface StrategieSignal {
  t: number;
  richtung: "hoch" | "tief";
  text: string;
}

export interface StrategieKennzahlen {
  anzahl: number;
  treffer_prozent: number;
  schnitt_prozent: number;
  bester_prozent: number;
  schlechtester_prozent: number;
  hinweis: string | null;
  abgedeckte_tage: number;
}

export interface StrategieAntwort {
  strategie: string;
  titel: string;
  zeitraum: string;
  von: string;
  bis: string;
  regel: string;
  signale: StrategieSignal[];
  kennzahlen: StrategieKennzahlen;
  fusszeile: string;
}

// --- Alarm ---
export interface Alarm {
  art: string;
  isin: string;
  text: string;
  preis: number;
  t: number;
}
