"use client";

import { useState, type SubmitEvent } from "react";

import { apiFetch, ApiError } from "../lib/api";
import { PasswordInput } from "./PasswordInput";


export function ChangeEmailForm() {
  const [newEmail, setNewEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSuccess(false);
    setSubmitting(true);

    try {
      await apiFetch("/users/email/change/", {
        method: "POST",
        body: JSON.stringify({ new_email: newEmail, password }),
      });
      setNewEmail("");
      setPassword("");
      setSuccess(true);
    } catch (err) {
      if (err instanceof ApiError && err.status === 403) {
        setError("Incorrect password.");
      } else {
        const fieldError = err instanceof ApiError ? err.firstFieldError() : null;
        setError(fieldError ?? "Something went wrong. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-4">
      <input
        type="email"
        value={newEmail}
        onChange={(e) => setNewEmail(e.target.value)}
        placeholder="New email"
        required
        className="rounded-lg border border-gray-300 px-4 py-2 focus:border-gray-500 focus:outline-none"
      />
      <PasswordInput
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        placeholder="Current password"
        required
      />

      {error && <p className="text-sm text-red-600">{error}</p>}
      {success && (
        <p className="text-sm text-green-600">
          Check your new email for a link to confirm the change.
        </p>
      )}

      <button
        type="submit"
        disabled={submitting}
        className="rounded-lg border border-gray-900 px-4 py-2 font-medium text-gray-900 transition-colors hover:bg-gray-100 disabled:opacity-50"
      >
        Change email
      </button>
    </form>
  );
}
