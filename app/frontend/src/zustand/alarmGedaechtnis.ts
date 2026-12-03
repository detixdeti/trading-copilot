const SCHLUESSEL = "chartapp.alarme.v1";
const MAX_ALTER_MS = 60 * 60 * 1000; // discard alarms older than 1 hour

function lade(): Set<string> {
  try {
    const roh = sessionStorage.getItem(SCHLUESSEL);
    if (!roh) return new Set();
    return new Set(JSON.parse(roh) as string[]);
  } catch {
    return new Set();
  }
}

function speichere(bekannt: Set<string>): void {
  try {
    sessionStorage.setItem(SCHLUESSEL, JSON.stringify([...bekannt]));
  } catch {
    // ignore
  }
}

function schluessel(isin: string, art: string, t: number): string {
  return `${isin}:${art}:${t}`;
}

export function istNeu(isin: string, art: string, t: number): boolean {
  const jetzt = Date.now();
  if (jetzt - t * 1000 > MAX_ALTER_MS) return false;
  const bekannt = lade();
  const k = schluessel(isin, art, t);
  if (bekannt.has(k)) return false;
  bekannt.add(k);
  speichere(bekannt);
  return true;
}
