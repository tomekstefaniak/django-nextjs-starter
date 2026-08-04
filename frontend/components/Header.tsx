"use client";

import Link from "next/link";

import { useAuth } from "../auth/useAuth";


// Shared by the marketing pages and the logged-in app - auth state comes from
// the root AuthProvider, so both render the same nav without refetching it
export function Header() {
  const auth = useAuth();

  return (
    <header className="sticky top-0 z-10 border-b border-gray-200 bg-white/80 backdrop-blur">
      <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3 sm:px-6">
        <div className="flex items-center gap-8 sm:gap-10">
          <Link href="/" className="text-lg font-semibold tracking-tight">
            App
          </Link>
          <Link
            href="/pricing"
            className="text-sm font-medium text-gray-600 hover:text-gray-900"
          >
            Pricing
          </Link>
        </div>

        <div className="flex items-center gap-2 sm:gap-3">
          {auth.status === "loading" ? null : auth.status === "authenticated" ? (
            <>
              <Link
                href="/panel"
                className="rounded-lg px-3 py-2 text-sm font-medium text-gray-900 transition-colors hover:bg-gray-100 sm:px-4"
              >
                Panel
              </Link>
              <Link
                href="/account"
                className="rounded-lg px-3 py-2 text-sm font-medium text-gray-900 transition-colors hover:bg-gray-100 sm:px-4"
              >
                Account
              </Link>
              <button
                type="button"
                onClick={() => auth.logout()}
                className="rounded-lg bg-gray-900 px-3 py-2 text-sm font-medium text-white transition-colors hover:bg-gray-700 sm:px-4"
              >
                Log out
              </button>
            </>
          ) : (
            <>
              <Link
                href="/login"
                className="rounded-lg px-3 py-2 text-sm font-medium text-gray-900 transition-colors hover:bg-gray-100 sm:px-4"
              >
                Sign in
              </Link>
              <Link
                href="/register"
                className="rounded-lg bg-gray-900 px-3 py-2 text-sm font-medium text-white transition-colors hover:bg-gray-700 sm:px-4"
              >
                Get started
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
