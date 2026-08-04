"use client";

import { useEffect, type ReactNode } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";

import { useAuth } from "./useAuth";


export function RequireAuth({ children }: { children: ReactNode }) {
  const auth = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  // Redirecting mid-render isn't allowed in a client component, so the guard
  // renders nothing and navigates from an effect
  useEffect(() => {
    if (auth.status !== "anonymous") return;

    const query = searchParams.toString();
    const next = encodeURIComponent(pathname + (query ? `?${query}` : ""));
    router.replace(`/login?next=${next}`);
  }, [auth.status, pathname, searchParams, router]);

  if (auth.status !== "authenticated") {
    return null;
  }

  return children;
}
