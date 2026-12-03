import { describe, it, expect } from "vitest";
import { zeitformatierer } from "../chart/zeitformat";

describe("zeitformatierer", () => {
  it("formats UTC timestamp in Berlin time (CET)", () => {
    // 2024-01-15 10:30 UTC = 11:30 CET
    const ts = new Date("2024-01-15T10:30:00Z").getTime() / 1000;
    const fmt = zeitformatierer("Europe/Berlin");
    expect(fmt(ts)).toBe("11:30");
  });

  it("formats UTC timestamp in New York time (EST)", () => {
    // 2024-01-15 15:00 UTC = 10:00 EST
    const ts = new Date("2024-01-15T15:00:00Z").getTime() / 1000;
    const fmt = zeitformatierer("America/New_York");
    expect(fmt(ts)).toBe("10:00");
  });

  it("formats summer time (CEST = UTC+2)", () => {
    // 2024-06-15 08:00 UTC = 10:00 CEST
    const ts = new Date("2024-06-15T08:00:00Z").getTime() / 1000;
    const fmt = zeitformatierer("Europe/Berlin");
    expect(fmt(ts)).toBe("10:00");
  });
});
