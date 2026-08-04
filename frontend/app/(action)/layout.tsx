import { Suspense } from "react";
import Link from "next/link";


// Bare shell for pages reached via emailed links or Stripe redirects - no
// header, no auth guard, since the visitor may well be logged out
export default function ActionLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-8 px-6 py-12">
      <Link href="/" className="text-lg font-semibold tracking-tight">
        App
      </Link>
      {/* These pages read the query string (and so bail out of prerendering),
          which needs a boundary above it or the whole route fails to build */}
      <div className="w-full max-w-sm">
        <Suspense>{children}</Suspense>
      </div>
    </div>
  );
}
