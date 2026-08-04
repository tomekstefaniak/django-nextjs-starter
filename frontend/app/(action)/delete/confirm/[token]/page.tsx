"use client";

import { use, useEffect, useState } from "react";

import { apiFetch } from "../../../../../lib/api";
import { useAuth } from "../../../../../auth/useAuth";


export default function ConfirmDeleteAccountPage({
  params,
}: {
  params: Promise<{ token: string }>;
}) {
  const { token } = use(params);
  const auth = useAuth();
  const [status, setStatus] = useState<"pending" | "success" | "error">("pending");

  useEffect(() => {
    apiFetch(`/users/delete/confirm/${token}/`, { method: "POST" })
      .then(() => setStatus("success"))
      .catch(() => setStatus("error"));
  }, [token]);

  useEffect(() => {
    if (status !== "success") return;

    const timeout = setTimeout(() => auth.logout(), 3000);
    return () => clearTimeout(timeout);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status]);

  if (status === "pending") {
    return <p className="text-center text-gray-600">Deleting your account...</p>;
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
      <h1 className="text-2xl font-semibold tracking-tight">Account deleted</h1>
      <p className="text-gray-600">Taking you back home...</p>
    </div>
  );
}
