import { describe, it, expect, beforeEach, vi } from "vitest";
import { laden, speichern } from "../zustand/schalter";

// Provide a real localStorage mock, since the jsdom environment uses a custom stub
function localStorageMock() {
  const store = new Map<string, string>();
  return {
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => store.set(k, v),
    removeItem: (k: string) => store.delete(k),
    clear: () => store.clear(),
    get length() { return store.size; },
    key: (i: number) => Array.from(store.keys())[i] ?? null,
  };
}

const mockStorage = localStorageMock();

beforeEach(() => {
  vi.stubGlobal("localStorage", mockStorage);
  mockStorage.clear();
});

describe("schalter laden/speichern", () => {
  it("returns defaults when localStorage is empty", () => {
    const s = laden();
    expect(s.zeitraum).toBe("1d");
    expect(s.ebenen.volumen).toBe(true);
    expect(s.ebenen.rsi).toBe(true);
  });

  it("round-trips a value through localStorage", () => {
    const s = laden();
    s.zeitraum = "5m";
    s.isin = "US0378331005";
    speichern(s);
    const geladen = laden();
    expect(geladen.zeitraum).toBe("5m");
    expect(geladen.isin).toBe("US0378331005");
  });

  it("merges saved ebenen with new defaults", () => {
    const s = laden();
    s.ebenen.volumen = false;
    speichern(s);
    const geladen = laden();
    expect(geladen.ebenen.volumen).toBe(false);
    expect(geladen.ebenen.ma).toBe(true);
  });

  it("falls back to defaults on invalid JSON", () => {
    mockStorage.setItem("chartapp.schalter.v1", "{invalid json}");
    const s = laden();
    expect(s.zeitraum).toBe("1d");
  });
});
