"use client";

import { useEffect } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import { apiFetch } from "../../../../lib/api";


// Stripe redirects here after checkout - we nudge a sync so the common case
// doesn't wait on the webhook at all, then show a brief message and send the
// user back to the panel
export default function CheckoutReturnPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const cancelled = searchParams.get("checkout") === "cancelled";

  useEffect(() => {
    apiFetch("/billing/sync/", { method: "POST" }).catch(() => {});

    const timeout = setTimeout(() => router.replace("/panel"), 3000);
    return () => clearTimeout(timeout);
  }, [router]);

  return (
    <div className="flex flex-col gap-4 text-center">
      <h1 className="text-2xl font-semibold tracking-tight">
        {cancelled ? "Checkout cancelled" : "Subscription updated"}
      </h1>
      <p className="text-gray-600">Taking you to your panel...</p>
    </div>
  );
}
