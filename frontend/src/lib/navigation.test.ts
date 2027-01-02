import { describe, expect, it } from "vitest";

import { NAV_ITEMS, filterNavItems, getNavItem } from "./navigation";

describe("navigation config", () => {
  it("lists the 16 modules from the product brief", () => {
    expect(NAV_ITEMS).toHaveLength(16);
  });

  it("has unique keys and unique paths", () => {
    expect(new Set(NAV_ITEMS.map((i) => i.key)).size).toBe(NAV_ITEMS.length);
    expect(new Set(NAV_ITEMS.map((i) => i.path)).size).toBe(NAV_ITEMS.length);
  });

  it("places every module under /app/ with a non-empty label", () => {
    for (const item of NAV_ITEMS) {
      expect(item.path.startsWith("/app/")).toBe(true);
      expect(item.label.trim().length).toBeGreaterThan(0);
    }
  });

  it("assigns a roadmap stage between 1 and 10 to each module", () => {
    for (const item of NAV_ITEMS) {
      expect(item.stage).toBeGreaterThanOrEqual(1);
      expect(item.stage).toBeLessThanOrEqual(10);
    }
  });

  it("gives every unbuilt module a list of planned capabilities", () => {
    for (const item of NAV_ITEMS.filter((i) => !i.implemented)) {
      expect(item.capabilities.length).toBeGreaterThan(0);
    }
  });

  it("marks the modules built through Stage 9 as implemented", () => {
    const implemented = NAV_ITEMS.filter((i) => i.implemented).map((i) => i.key);
    expect(implemented.sort()).toEqual(["ai", "approvals", "automations", "calendar", "dashboard", "documents", "email", "excel", "meetings", "presentations", "reports", "research", "settings", "stakeholders", "tasks"]);
  });
});

describe("filterNavItems", () => {
  it("returns all modules for an empty query", () => {
    expect(filterNavItems("   ")).toHaveLength(NAV_ITEMS.length);
  });

  it("matches labels case-insensitively", () => {
    const results = filterNavItems("EMAIL");
    expect(results.map((r) => r.key)).toContain("email");
  });

  it("returns nothing for an unknown query", () => {
    expect(filterNavItems("zzz-no-match")).toEqual([]);
  });
});

describe("getNavItem", () => {
  it("returns the matching item", () => {
    expect(getNavItem("tasks").label).toBe("Task Manager");
  });
});
