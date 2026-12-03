import { describe, it, expect } from "vitest";
import { volumenFarbe } from "../chart/ebenen/kerzen";

describe("volumenFarbe", () => {
  it("returns green when close >= open", () => {
    expect(volumenFarbe(100, 105)).toContain("34,197,94");
    expect(volumenFarbe(100, 100)).toContain("34,197,94");
  });

  it("returns red when close < open", () => {
    expect(volumenFarbe(105, 100)).toContain("239,68,68");
  });
});
