import { Suspense } from "react";

import { RequireAuth } from "../../auth/RequireAuth";
import { Header } from "../../components/Header";


export default function AppLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <>
      <Header />
      {/* The guard reads the query string to build ?next=, which bails out of
          prerendering and needs a boundary above it */}
      <Suspense>
        <RequireAuth>{children}</RequireAuth>
      </Suspense>
    </>
  );
}
