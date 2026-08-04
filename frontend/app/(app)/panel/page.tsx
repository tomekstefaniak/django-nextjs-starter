"use client";

import { useAuth } from "../../../auth/useAuth";


export default function PanelPage() {
  const auth = useAuth();

  if (auth.status !== "authenticated") {
    return null;
  }

  return (
    <main className="flex flex-col items-center gap-4 px-6 py-16 text-center">
      <h1 className="text-2xl font-semibold tracking-tight">Panel</h1>
      <p className="text-gray-600">Signed in as {auth.user.email}</p>
    </main>
  );
}
