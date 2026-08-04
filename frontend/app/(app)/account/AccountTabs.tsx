"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";


const TABS = [
  { href: "/account/general", label: "General" },
  { href: "/account/subscription", label: "Subscription" },
];

// Split out of the layout because active-tab styling needs the pathname, and
// layouts don't re-render on navigation
export function AccountTabs() {
  const pathname = usePathname();

  return (
    <nav className="flex gap-1 sm:w-40 sm:shrink-0 sm:flex-col">
      {TABS.map((tab) => {
        const isActive = pathname === tab.href;

        return (
          <Link
            key={tab.href}
            href={tab.href}
            className={`rounded-lg px-3 py-2 text-sm transition-colors ${
              isActive
                ? "bg-gray-200 font-medium text-gray-900"
                : "bg-gray-100 text-gray-600 hover:bg-gray-200 hover:text-gray-900"
            }`}
          >
            {tab.label}
          </Link>
        );
      })}
    </nav>
  );
}
