import { describe, expect, it } from "vitest";

import { ApiError } from "../api/client";
import { describeError, fieldErrorsFrom } from "./formErrors";

describe("fieldErrorsFrom", () => {
  it("maps server field names onto form fields", () => {
    const err = new ApiError(422, "VALIDATION_ERROR", "bad", [
      { field: "body.new_password", message: "too short" },
    ]);
    expect(fieldErrorsFrom(err, { new_password: "password" })).toEqual({ password: "too short" });
  });

  it("falls back to a form-level message for unmapped details", () => {
    const err = new ApiError(422, "VALIDATION_ERROR", "The request contains invalid data.", [
      { field: "unknown", message: "x" },
    ]);
    expect(fieldErrorsFrom(err)).toEqual({ form: "The request contains invalid data." });
  });

  it("explains rate limiting in plain language", () => {
    expect(describeError(new ApiError(429, "RATE_LIMITED", "x"))).toMatch(/Too many attempts/);
  });
});
