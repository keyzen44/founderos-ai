import { describe, expect, it } from "vitest";

import { resultMessage } from "./SuggestedActionsCard";

describe("resultMessage", () => {
  it("turns a task reference into a sentence", () => {
    expect(resultMessage("task:8")).toBe("Task #8 was created.");
  });

  it("turns an event reference into a sentence", () => {
    expect(resultMessage("event:3")).toBe("Event #3 was created.");
  });

  it("passes other text through and falls back to Done", () => {
    expect(resultMessage("Already handled")).toBe("Already handled");
    expect(resultMessage("")).toBe("Done.");
  });
});
