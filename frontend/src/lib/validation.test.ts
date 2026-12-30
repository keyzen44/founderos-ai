import { describe, expect, it } from "vitest";

import {
  PASSWORD_MIN_LENGTH,
  validateConfirmPassword,
  validateEmail,
  validatePassword,
  validateRequired,
} from "./validation";

describe("validateEmail", () => {
  it("requires a value", () => {
    expect(validateEmail("   ")).toBe("Email is required.");
  });

  it("rejects malformed addresses", () => {
    expect(validateEmail("founder@")).not.toBeNull();
    expect(validateEmail("no-at-sign.com")).not.toBeNull();
  });

  it("accepts a normal address", () => {
    expect(validateEmail("founder@example.com")).toBeNull();
  });
});

describe("validatePassword", () => {
  it("requires the minimum length", () => {
    expect(validatePassword("short")).toBe(`Use at least ${PASSWORD_MIN_LENGTH} characters.`);
  });

  it("rejects excessively long passwords", () => {
    expect(validatePassword("x".repeat(129))).not.toBeNull();
  });

  it("accepts a password within bounds", () => {
    expect(validatePassword("correct-horse-battery")).toBeNull();
  });
});

describe("validateRequired", () => {
  it("treats whitespace-only input as empty", () => {
    expect(validateRequired("  ", "Full name")).toBe("Full name is required.");
  });

  it("enforces the maximum length", () => {
    expect(validateRequired("a".repeat(121), "Full name")).not.toBeNull();
  });
});

describe("validateConfirmPassword", () => {
  it("detects a mismatch", () => {
    expect(validateConfirmPassword("abc", "abd")).toBe("Passwords do not match.");
  });

  it("accepts matching values", () => {
    expect(validateConfirmPassword("abc", "abc")).toBeNull();
  });
});
