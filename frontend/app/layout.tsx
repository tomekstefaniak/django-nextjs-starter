import type { Metadata } from "next";

import { AuthProvider } from "../auth/AuthContext";
import { Footer } from "../components/Footer";
import "./globals.css";

export const metadata: Metadata = {
  title: "App",
  description: "A starter web app with authentication and subscription billing.",
  icons: { icon: "/favicon.svg" },
};

// AuthProvider sits at the root so every page - marketing and logged-in alike -
// reads one auth state from a single /users/me/ call
export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="h-full">
      <body className="flex min-h-full flex-col">
        <AuthProvider>
          <div className="min-h-screen">{children}</div>
          <Footer />
        </AuthProvider>
      </body>
    </html>
  );
}
