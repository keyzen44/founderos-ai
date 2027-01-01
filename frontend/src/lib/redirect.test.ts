import { describe, expect, it } from "vitest";

import { safeNextPath } from "./redirect";

describe("safeNextPath", () => {
  it("allows plain in-app paths", () => {
    expect(safeNextPath("/app/tasks")).toBe("/app/tasks");
    expect(safeNextPath("/app/tasks?view=overdue")).toBe("/app/tasks?view=overdue");
  });

  it("falls back to the dashboard for missing values", () => {
    expect(safeNextPath(null)).toBe("/app/dashboard");
    expect(safeNextPath("")).toBe("/app/dashboard");
  });

  it("blocks external and protocol-relative redirects", () => {
    expect(safeNextPath("https://evil.example")).toBe("/app/dashboard");
    expect(safeNextPath("//evil.example")).toBe("/app/dashboard");
    expect(safeNextPath("/\\evil.example")).toBe("/app/dashboard");
  });
});
