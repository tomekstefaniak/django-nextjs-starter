import { Suspense } from "react";
import Link from "next/link";

import { RequireAnonymous } from "../../auth/RequireAnonymous";


export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-8 px-6 py-12">
      <Link href="/" className="text-lg font-semibold tracking-tight">
        App
      </Link>
      {/* The guard reads ?next= from the query string, which bails out of
          prerendering and needs a boundary above it */}
      <div className="w-full max-w-sm">
        <Suspense>
          <RequireAnonymous>{children}</RequireAnonymous>
        </Suspense>
      </div>
    </div>
  );
}
