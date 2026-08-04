"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { apiFetch, ApiError } from "../../lib/api";
import { useAuth } from "../../auth/useAuth";
import { Header } from "../../components/Header";


// slug must match a Plan.slug in the backend, see billing/models.py
type Plan = {
  slug: string | null;
  name: string;
  price: string;
  features: string[];
};

const PLANS: Plan[] = [
  {
    // Free is the default for every account - nothing to sign up for separately
    slug: null,
    name: "Free",
    price: "$0",
    features: ["Core features", "1 project", "Community support"],
  },
  {
    slug: "pro_monthly",
    name: "Pro",
    price: "$9.99/mo",
    features: ["Everything in Free", "Unlimited projects", "Email support"],
  },
  {
    slug: "ultimate_monthly",
    name: "Ultimate",
    price: "$19.99/mo",
    features: ["Everything in Pro", "Advanced analytics", "Priority support"],
  },
  {
    slug: "enterprise_monthly",
    name: "Enterprise",
    price: "$49.99/mo",
    features: [
      "Everything in Ultimate",
      "SSO and audit logs",
      "Dedicated account manager",
    ],
  },
];

// A subscription still collecting/attempting payment - anything else
// (canceled, incomplete_expired) is treated as "no current plan"
const LIVE_STATUSES = new Set([
  "active",
  "trialing",
  "past_due",
  "unpaid",
  "incomplete",
  "paused",
]);

type Subscription = {
  plan: { slug: string; name: string } | null;
  status: string | null;
};

export default function PricingPage() {
  const auth = useAuth();
  const router = useRouter();
  // null means "resolved, but on no live plan" - undefined means "not fetched
  // yet". Only ever set for an authenticated visitor; an anonymous one is
  // resolved by auth.status alone, with no request to make
  const [fetchedPlanSlug, setFetchedPlanSlug] = useState<string | null | undefined>(
    undefined,
  );
  const [error, setError] = useState(false);
  const [pending, setPending] = useState<string | null>(null);

  const currentPlanSlug = auth.status === "authenticated" ? fetchedPlanSlug : null;
  const resolved = auth.status === "anonymous" || fetchedPlanSlug !== undefined;

  useEffect(() => {
    if (auth.status !== "authenticated") return;

    apiFetch<Subscription>("/billing/subscription/")
      .then((subscription) => {
        setFetchedPlanSlug(
          LIVE_STATUSES.has(subscription.status ?? "")
            ? subscription.plan?.slug ?? null
            : null,
        );
      })
      .catch((err) => {
        // 404 just means "never subscribed", every other failure leaves the
        // buttons in their plain Subscribe state
        if (!(err instanceof ApiError && err.status === 404)) {
          console.error("Failed to load the current subscription", err);
        }
        setFetchedPlanSlug(null);
      });
  }, [auth.status]);

  async function startCheckout(slug: string) {
    setError(false);
    setPending(slug);

    try {
      const { url } = await apiFetch<{ url: string }>("/billing/checkout/", {
        method: "POST",
        body: JSON.stringify({ plan_slug: slug }),
      });
      window.location.assign(url);
    } catch (err) {
      console.error("Failed to start checkout", err);
      setError(true);
      setPending(null);
    }
  }

  async function goToPortal(slug: string) {
    setError(false);
    setPending(slug);

    try {
      const { url } = await apiFetch<{ url: string }>("/billing/portal/", {
        method: "POST",
      });
      window.location.assign(url);
    } catch (err) {
      console.error("Failed to open the billing portal", err);
      setError(true);
      setPending(null);
    }
  }

  function handleClick(slug: string) {
    // Anonymous visitors go log in first - once logged in they land back on
    // this page and can click Subscribe again
    if (auth.status !== "authenticated") {
      router.push("/login?next=%2Fpricing");
      return;
    }

    // Switching plans always goes through the billing portal, which modifies
    // the existing subscription - our backend never handles it directly
    if (currentPlanSlug) {
      goToPortal(slug);
    } else {
      startCheckout(slug);
    }
  }

  return (
    <>
      <Header />
      <main className="mx-auto flex max-w-6xl flex-col items-center justify-center gap-16 px-6 py-32">
        <div className="flex flex-col items-center gap-4 text-center">
          <h1 className="text-4xl font-semibold tracking-tight md:text-5xl">Pricing</h1>
          <p className="max-w-md text-lg text-gray-600">
            Simple pricing that scales with you.
          </p>
        </div>

        {/* Held back until the subscription state resolves, to avoid a flash of
            the wrong (logged-out-looking) button states */}
        {resolved && (
          <div className="grid w-full gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {PLANS.map((plan) => {
              const isCurrent = plan.slug !== null && plan.slug === currentPlanSlug;

              return (
                <div
                  key={plan.name}
                  className={`flex flex-col gap-6 rounded-2xl p-8 ${
                    isCurrent
                      ? "border-2 border-purple-500"
                      : "border border-gray-200"
                  }`}
                >
                  <div className="flex flex-col gap-1">
                    <h2 className="text-xl font-semibold tracking-tight">{plan.name}</h2>
                    <p className="text-3xl font-semibold tracking-tight">{plan.price}</p>
                  </div>

                  <ul className="flex flex-col gap-2 text-sm text-gray-600">
                    {plan.features.map((feature) => (
                      <li key={feature}>{feature}</li>
                    ))}
                  </ul>

                  {plan.slug === null ? (
                    <p className="mt-auto rounded-lg bg-gray-100 px-4 py-2 text-center text-sm font-medium text-gray-600">
                      Included with every account
                    </p>
                  ) : (
                    <button
                      type="button"
                      onClick={() => handleClick(plan.slug!)}
                      disabled={isCurrent || pending !== null}
                      className="mt-auto rounded-lg bg-gray-900 px-4 py-2 text-center text-sm font-medium text-white transition-colors hover:enabled:bg-gray-700 disabled:cursor-default disabled:opacity-50"
                    >
                      {isCurrent
                        ? "Your current plan"
                        : currentPlanSlug
                          ? "Switch"
                          : "Subscribe"}
                    </button>
                  )}
                </div>
              );
            })}
          </div>
        )}

        {error && (
          <p className="text-sm text-red-600">Something went wrong. Please try again.</p>
        )}
      </main>
    </>
  );
}
