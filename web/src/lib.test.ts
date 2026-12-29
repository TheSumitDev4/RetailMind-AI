import { describe, expect, it } from "vitest";
import { money, shift, qs, csv, fmt } from "./lib";
describe("Indian reports", () => {
  it("groups lakh and crore", () => {
    expect(money(12345678)).toBe("₹1,23,45,678");
    expect(money(13000000, true)).toBe("₹1.3 Cr");
    expect(money(150000, true)).toBe("₹1.5 L");
  });
  it("uses UTC calendar dates", () => {
    expect(shift("2024-03-01", -1)).toBe("2024-02-29");
    expect(fmt("2026-11-30", true)).toBe("30 Nov 2026");
  });
  it("omits all-store filters and encodes names", () =>
    expect(qs({ sku: "", store: "New Delhi" })).toBe("?store=New+Delhi"));
  it("escapes CSV and spreadsheet formulas", () =>
    expect(csv([{ name: "=test", value: 'a,"b"' }])).toBe(
      '"name","value"\r\n"\'=test","a,""b"""',
    ));
});
