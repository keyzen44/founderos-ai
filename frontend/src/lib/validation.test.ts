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

  it("rejects passwords over 72 bytes, the bcrypt limit", () => {
    expect(validatePassword("a".repeat(73))).not.toBeNull();
    expect(validatePassword("a".repeat(72))).toBeNull();
  });

  it("counts multi-byte characters by their UTF-8 size", () => {
    // 36 two-byte characters = 72 bytes (allowed); 37 = 74 bytes (rejected).
    expect(validatePassword("é".repeat(36))).toBeNull();
    expect(validatePassword("é".repeat(37))).not.toBeNull();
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
