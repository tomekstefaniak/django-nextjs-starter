"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import { apiFetch, ApiError } from "../../../../lib/api";


type Subscription = {
  plan: { slug: string; name: string } | null;
  status: string | null;
  current_period_end: string | null;
  cancel_at_period_end: boolean | null;
};

const ACTIVE_STATUSES = new Set(["active", "trialing"]);

export default function AccountSubscriptionPage() {
  const [subscription, setSubscription] = useState<Subscription | null | undefined>(undefined);
  const [error, setError] = useState<string | null>(null);
  const [redirecting, setRedirecting] = useState(false);

  useEffect(() => {
    apiFetch<Subscription>("/billing/subscription/")
      .then(setSubscription)
      .catch((err) => {
        if (err instanceof ApiError && err.status === 404) {
          setSubscription(null);
        } else {
          setError("Couldn't load your subscription. Please try again later.");
        }
      });
  }, []);

  async function goToPortal() {
    setError(null);
    setRedirecting(true);

    try {
      const { url } = await apiFetch<{ url: string }>("/billing/portal/", { method: "POST" });
      window.location.href = url;
    } catch {
      setError("Something went wrong. Please try again.");
      setRedirecting(false);
    }
  }

  const hasAccess = subscription != null && ACTIVE_STATUSES.has(subscription.status ?? "");

  if (subscription === undefined) {
    return null;
  }

  return (
    <div className="flex flex-col gap-6">
      {hasAccess && subscription ? (
        <div className="flex flex-col gap-4">
          <dl className="flex flex-col gap-4">
            <div className="flex flex-col gap-1">
              <dt className="text-sm text-gray-600">Plan</dt>
              <dd className="font-medium">{subscription.plan?.name}</dd>
            </div>
            <div className="flex flex-col gap-1">
              <dt className="text-sm text-gray-600">Status</dt>
              <dd className="font-medium capitalize">{subscription.status}</dd>
            </div>
            {subscription.current_period_end && (
              <div className="flex flex-col gap-1">
                <dt className="text-sm text-gray-600">
                  {subscription.cancel_at_period_end ? "Ends on" : "Renews on"}
                </dt>
                <dd className="font-medium">
                  {new Date(subscription.current_period_end).toLocaleDateString()}
                </dd>
              </div>
            )}
          </dl>

          <button
            type="button"
            onClick={goToPortal}
            disabled={redirecting}
            className="self-start rounded-lg border border-gray-900 px-4 py-2 font-medium text-gray-900 transition-colors hover:bg-gray-100 disabled:opacity-50"
          >
            Manage subscription
          </button>
        </div>
      ) : (
        <div className="flex flex-col gap-4">
          <p className="text-sm text-gray-600">
            You&apos;re on the free plan.{" "}
            <Link href="/pricing" className="font-medium text-gray-900 underline">
              See paid plans
            </Link>
            .
          </p>
        </div>
      )}

      {error && <p className="text-sm text-red-600">{error}</p>}
    </div>
  );
}
