"use client";

import { use, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { apiFetch } from "../../../../../lib/api";
import { useAuth } from "../../../../../auth/useAuth";


export default function ConfirmRegistrationPage({
  params,
}: {
  params: Promise<{ token: string }>;
}) {
  const { token } = use(params);
  const router = useRouter();
  const auth = useAuth();
  const [status, setStatus] = useState<"pending" | "success" | "error">("pending");

  useEffect(() => {
    apiFetch(`/users/register/confirm/${token}/`, { method: "POST" })
      .then(() => auth.refresh())
      .then(() => setStatus("success"))
      .catch(() => setStatus("error"));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  useEffect(() => {
    if (status !== "success") return;

    const timeout = setTimeout(() => router.replace("/panel"), 3000);
    return () => clearTimeout(timeout);
  }, [status, router]);

  if (status === "pending") {
    return <p className="text-center text-gray-600">Confirming your account...</p>;
  }

  if (status === "error") {
    return (
      <div className="flex flex-col gap-4 text-center">
        <h1 className="text-2xl font-semibold tracking-tight">Link expired</h1>
        <p className="text-gray-600">
          This confirmation link is invalid or already used.
        </p>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-4 text-center">
      <h1 className="text-2xl font-semibold tracking-tight">Account confirmed</h1>
      <p className="text-gray-600">Taking you to your panel...</p>
    </div>
  );
}
