"use client";

import { useEffect, type ReactNode } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import { useAuth } from "./useAuth";


export function RequireAnonymous({ children }: { children: ReactNode }) {
  const auth = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();

  useEffect(() => {
    if (auth.status !== "authenticated") return;

    router.replace(searchParams.get("next") ?? "/panel");
  }, [auth.status, searchParams, router]);

  if (auth.status === "authenticated") {
    return null;
  }

  return children;
}
