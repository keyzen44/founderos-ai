import { ApiError } from "../api/client";

export type FieldErrors = Record<string, string>;

/** Human-readable text for any thrown error. Server messages are already user-facing. */
export function describeError(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 0) return err.message;
    if (err.status === 429) return "Too many attempts. Wait a minute and try again.";
    if (err.status >= 500) return "Something went wrong on our side. Please try again.";
    return err.message;
  }
  return "Something went wrong. Please try again.";
}

/**
 * Maps server validation details onto form fields. `fieldMap` converts server
 * field names (e.g. `new_password`) to form keys (e.g. `password`). Details that
 * match no field are returned under `form` so they still reach the user.
 */
export function fieldErrorsFrom(err: unknown, fieldMap: Record<string, string> = {}): FieldErrors {
  if (!(err instanceof ApiError)) return { form: describeError(err) };
  const out: FieldErrors = {};
  for (const detail of err.details) {
    const serverField = typeof detail.field === "string" ? detail.field.split(".").pop() ?? "" : "";
    const formField = fieldMap[serverField];
    if (formField) out[formField] = detail.message ?? err.message;
  }
  if (Object.keys(out).length === 0) out.form = describeError(err);
  return out;
}
