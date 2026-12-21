import { describe, expect, it } from "vitest";
import { formatEventCardDate } from "./formatEventDate";

describe("formatEventCardDate", () => {
  it("shows only the time range for a single-day event", () => {
    expect(formatEventCardDate("2026-11-15T08:00:00", "2026-11-15T17:30:00")).toBe("8h-17h30");
  });

  it("shows a single time when start equals end", () => {
    expect(formatEventCardDate("2026-11-15T08:00:00", "2026-11-15T08:00:00")).toBe("8h");
  });

  it("shows nothing for an all-day single-day event", () => {
    expect(formatEventCardDate("2026-11-15T00:00:00", "2026-11-15T00:00:00")).toBe("");
  });

  it("shows short dates without year for a multi-day event", () => {
    const label = formatEventCardDate("2026-11-14T00:00:00", "2026-11-15T00:00:00");
    expect(label).toContain("14");
    expect(label).toContain("15");
    expect(label).not.toContain("2026");
  });
});
