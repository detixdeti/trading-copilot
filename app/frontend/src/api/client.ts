import type { ChartAntwort, SucheAntwort, WatchlistAntwort, Zeitraum } from "./typen";

async function apiFetch<T>(pfad: string, optionen?: RequestInit): Promise<T> {
  const r = await fetch(pfad, optionen);
  if (!r.ok) {
    let fehlermeldung = `HTTP ${r.status}`;
    try {
      const body = await r.json();
      fehlermeldung = body?.detail?.fehler ?? body?.fehler ?? fehlermeldung;
    } catch {
      // ignore parse errors
    }
    throw new Error(fehlermeldung);
  }
  return r.json() as Promise<T>;
}

export function suche(q: string): Promise<SucheAntwort> {
  return apiFetch(`/api/suche?q=${encodeURIComponent(q)}`);
}

export function chart(isin: string, zeitraum: Zeitraum): Promise<ChartAntwort> {
  return apiFetch(`/api/chart?isin=${encodeURIComponent(isin)}&zeitraum=${zeitraum}`);
}

export function watchlistLaden(): Promise<WatchlistAntwort> {
  return apiFetch("/api/watchlist");
}

export function watchlistSpeichern(isins: string[]): Promise<WatchlistAntwort> {
  return apiFetch("/api/watchlist", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ isins }),
  });
}
