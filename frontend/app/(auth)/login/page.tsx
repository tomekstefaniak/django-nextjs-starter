"use client";

import { useState, type SubmitEvent } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";

import { useAuth } from "../../../auth/useAuth";
import { ApiError } from "../../../lib/api";
import { PasswordInput } from "../../../components/PasswordInput";
import { OAuthButtons } from "../../../components/OAuthButtons";


const OAUTH_ERROR_MESSAGES: Record<string, string> = {
  unverified_email: "That provider didn't confirm your email address, so we can't sign you in.",
  oauth_cancelled: "Sign-in was cancelled.",
  provider_collision:
    "That email already belongs to an account that's linked to a different account with this provider.",
};

export default function LoginPage() {
  const auth = useAuth();
  const searchParams = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(
    OAUTH_ERROR_MESSAGES[searchParams.get("error") ?? ""] ?? null,
  );
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);

    try {
      await auth.login(email, password);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setError("Incorrect email or password.");
      } else {
        setError("Something went wrong. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-2xl font-semibold tracking-tight">Sign in</h1>

      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        <input
          type="email"
          name="email"
          autoComplete="username"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="Email"
          required
          className="rounded-lg border border-gray-300 px-4 py-2 focus:outline-none focus:ring-2 focus:ring-gray-900"
        />
        <PasswordInput
          name="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder="Password"
          required
        />

        {error && <p className="text-sm text-red-600">{error}</p>}

        <button
          type="submit"
          disabled={submitting}
          className="rounded-lg bg-gray-900 px-4 py-2 font-medium text-white transition-colors hover:bg-gray-700 disabled:opacity-50"
        >
          Sign in
        </button>
      </form>

      <div className="flex flex-col gap-2 text-sm text-gray-600">
        <Link href="/password/reset" className="hover:underline">
          Forgot your password?
        </Link>
        <p>
          No account?{" "}
          <Link href="/register" className="font-medium text-gray-900 hover:underline">
            Get started
          </Link>
        </p>
      </div>

      <OAuthButtons />
    </div>
  );
}
