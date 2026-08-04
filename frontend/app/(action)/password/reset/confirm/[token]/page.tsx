"use client";

import { use, useEffect, useState, type SubmitEvent } from "react";
import { useRouter } from "next/navigation";

import { apiFetch, ApiError } from "../../../../../../lib/api";
import { PasswordInput } from "../../../../../../components/PasswordInput";
import { useAuth } from "../../../../../../auth/useAuth";


export default function ConfirmPasswordResetPage({
  params,
}: {
  params: Promise<{ token: string }>;
}) {
  const { token } = use(params);
  const router = useRouter();
  const auth = useAuth();
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [status, setStatus] = useState<"form" | "success">("form");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (status !== "success") return;

    const timeout = setTimeout(() => router.replace("/panel"), 3000);
    return () => clearTimeout(timeout);
  }, [status, router]);

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    if (password !== confirmPassword) {
      setError("Passwords don't match.");
      return;
    }

    setSubmitting(true);

    try {
      await apiFetch(`/users/password/reset/confirm/${token}/`, {
        method: "POST",
        body: JSON.stringify({ password }),
      });
      await auth.refresh();
      setStatus("success");
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setError("This reset link is invalid or already used.");
      } else {
        setError("Something went wrong. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  if (status === "success") {
    return (
      <div className="flex flex-col gap-4 text-center">
        <h1 className="text-2xl font-semibold tracking-tight">Password updated</h1>
        <p className="text-gray-600">Taking you to your panel...</p>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-2xl font-semibold tracking-tight">Choose a new password</h1>

      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        <PasswordInput
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder="New password"
          required
        />
        <PasswordInput
          value={confirmPassword}
          onChange={(e) => setConfirmPassword(e.target.value)}
          placeholder="Confirm new password"
          required
        />

        {error && <p className="text-sm text-red-600">{error}</p>}

        <button
          type="submit"
          disabled={submitting}
          className="rounded-lg bg-gray-900 px-4 py-2 font-medium text-white transition-colors hover:bg-gray-700 disabled:opacity-50"
        >
          Update password
        </button>
      </form>
    </div>
  );
}
