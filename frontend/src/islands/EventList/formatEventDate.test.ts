import { describe, expect, it } from "vitest";
import { formatEventCardDate } from "./formatEventDate";

describe("formatEventCardDate", () => {
  it("shows only the time range for a single-day event", () => {
    expect(formatEventCardDate("2026-11-15T08:00:00", "2026-11-15T17:30:00")).toBe("8h – 17h30");
  });

  it("shows only the time range when crossing midnight but shorter than 24 hours", () => {
    expect(formatEventCardDate("2026-12-26T22:00:00", "2026-12-27T04:00:00")).toBe("22h – 4h");
  });

  it("shows a single time when start equals end", () => {
    expect(formatEventCardDate("2026-11-15T08:00:00", "2026-11-15T08:00:00")).toBe("8h");
  });

  it("shows nothing for an all-day single-day event", () => {
    expect(formatEventCardDate("2026-11-15T00:00:00", "2026-11-15T00:00:00")).toBe("");
  });

  it("shows short dates without year for a multi-day event in the same month", () => {
    expect(formatEventCardDate("2027-01-03T08:00:00", "2027-01-04T17:00:00")).toBe(
      "Dim. 3 → lun. 4 janv.",
    );
  });

  it("shows both months when a multi-day event spans two months", () => {
    expect(formatEventCardDate("2027-01-31T08:00:00", "2027-02-01T17:00:00")).toBe(
      "Dim. 31 janv. → lun. 1 févr.",
    );
  });

  it("returns empty string for invalid dates", () => {
    expect(formatEventCardDate("invalid", "2026-11-15T08:00:00")).toBe("");
  });
});
