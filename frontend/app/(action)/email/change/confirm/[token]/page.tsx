"use client";

import { use, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { apiFetch } from "../../../../../../lib/api";
import { useAuth } from "../../../../../../auth/useAuth";


export default function ConfirmChangeEmailPage({
  params,
}: {
  params: Promise<{ token: string }>;
}) {
  const { token } = use(params);
  const router = useRouter();
  const auth = useAuth();
  const [status, setStatus] = useState<"pending" | "success" | "error">("pending");

  useEffect(() => {
    apiFetch(`/users/email/change/confirm/${token}/`, { method: "POST" })
      .then(() => auth.refresh())
      .then(() => setStatus("success"))
      .catch(() => setStatus("error"));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  useEffect(() => {
    if (status !== "success") return;

    const timeout = setTimeout(() => router.replace("/account"), 3000);
    return () => clearTimeout(timeout);
  }, [status, router]);

  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-4 px-6 py-12 text-center">
      {status === "pending" && <p className="text-gray-600">Confirming your new email...</p>}

      {status === "error" && (
        <>
          <h1 className="text-2xl font-semibold tracking-tight">Link expired</h1>
          <p className="text-gray-600">This confirmation link is invalid or already used.</p>
        </>
      )}

      {status === "success" && (
        <>
          <h1 className="text-2xl font-semibold tracking-tight">Email updated</h1>
          <p className="text-gray-600">Taking you to your account...</p>
        </>
      )}
    </div>
  );
}
