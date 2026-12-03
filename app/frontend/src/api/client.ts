import type { ChartAntwort, SucheAntwort, WatchlistAntwort, Zeitraum, JournalAntwort, IdeenAntwort } from "./typen";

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

export function chart(isin: string, zeitraum: Zeitraum, atrAusZeitraum = false): Promise<ChartAntwort> {
  const params = new URLSearchParams({ isin, zeitraum });
  if (atrAusZeitraum) params.set("atr_aus_zeitraum", "true");
  return apiFetch(`/api/chart?${params}`);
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

export function journalLaden(isin?: string): Promise<JournalAntwort> {
  const params = isin ? `?isin=${encodeURIComponent(isin)}` : "";
  return apiFetch(`/api/journal${params}`);
}

export function ideenLaden(isin: string): Promise<IdeenAntwort> {
  return apiFetch(`/api/ideen?isin=${encodeURIComponent(isin)}`);
}

export function strategieLaden(
  isin: string,
  name: string,
  seite: "long" | "short" = "long",
): Promise<import("./typen").StrategieAntwort> {
  return apiFetch(`/api/strategie?${new URLSearchParams({ isin, name, seite })}`);
}
