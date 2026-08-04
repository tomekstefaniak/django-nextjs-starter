"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

import { apiFetch } from "../../../../lib/api";


// Stripe redirects here after the billing portal - we nudge a sync so the
// common case doesn't wait on the webhook at all, then show a brief message
// and send the user to their subscription tab
export default function PortalReturnPage() {
  const router = useRouter();

  useEffect(() => {
    apiFetch("/billing/sync/", { method: "POST" }).catch(() => {});

    const timeout = setTimeout(
      () => router.replace("/account/subscription"),
      3000,
    );
    return () => clearTimeout(timeout);
  }, [router]);

  return (
    <div className="flex flex-col gap-4 text-center">
      <h1 className="text-2xl font-semibold tracking-tight">Coming back from portal</h1>
      <p className="text-gray-600">Taking you to your subscription settings...</p>
    </div>
  );
}
