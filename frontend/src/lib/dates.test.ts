import { describe, expect, it } from "vitest";

import { addDays, addMonths, dayDelta, formatDue, monthGrid, nowWallInZone, startOfWeek, weekDays } from "./dates";

describe("calendar date arithmetic", () => {
  it("adds days across month and year boundaries", () => {
    expect(addDays("2026-12-31", 1)).toBe("2027-01-01");
    expect(addDays("2027-03-01", -1)).toBe("2027-02-28");
  });

  it("clamps months to the end of the target month", () => {
    expect(addMonths("2027-01-31", 1)).toBe("2027-02-28");
    expect(addMonths("2028-01-31", 1)).toBe("2028-02-29");
  });

  it("finds the Monday that starts the week", () => {
    expect(startOfWeek("2027-01-10")).toBe("2027-01-04"); // a Sunday belongs to the week starting the Monday before
    expect(startOfWeek("2027-01-04")).toBe("2027-01-04");
    expect(weekDays("2027-01-06")).toHaveLength(7);
    expect(weekDays("2027-01-06")[0]).toBe("2027-01-04");
  });

  it("builds a six-week month grid", () => {
    const grid = monthGrid("2027-02-15");
    expect(grid).toHaveLength(42);
    expect(grid[0]).toBe("2027-02-01"); // 1 Feb 2027 is itself a Monday
    expect(grid).toContain("2027-02-28");
  });

  it("counts whole days from today", () => {
    expect(dayDelta("2027-01-12", "2027-01-10")).toBe(2);
    expect(dayDelta("2027-01-08", "2027-01-10")).toBe(-2);
  });
});

describe("zone-aware wall clock", () => {
  it("reads the current time in the user's zone, not the browser's", () => {
    // 2027-01-10 20:00 UTC is 01:30 on 11 Jan in Kolkata.
    const now = new Date("2027-01-10T20:00:00Z");
    expect(nowWallInZone("Asia/Kolkata", now)).toBe("2027-01-11T01:30");
    expect(nowWallInZone("UTC", now)).toBe("2027-01-10T20:00");
  });

  it("formats deadlines without shifting them", () => {
    expect(formatDue("2027-01-15T17:00")).toBe("15 Jan 2027, 17:00");
    expect(formatDue(null)).toBe("No deadline");
  });
});
