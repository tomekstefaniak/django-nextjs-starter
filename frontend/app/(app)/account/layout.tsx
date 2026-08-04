import { AccountTabs } from "./AccountTabs";


export default function AccountLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-8 px-6 py-16">
      <h1 className="text-2xl font-semibold tracking-tight">Account</h1>

      <div className="flex flex-col gap-6 sm:flex-row sm:gap-12">
        <AccountTabs />

        <div className="min-w-0 flex-1">{children}</div>
      </div>
    </main>
  );
}
