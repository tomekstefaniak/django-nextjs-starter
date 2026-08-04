"use client";

import { useEffect, useState, type ReactNode } from "react";
import { useSearchParams } from "next/navigation";

import { useAuth } from "../../../../auth/useAuth";
import { apiFetch, ApiError } from "../../../../lib/api";
import { GitHubIcon, GoogleIcon } from "../../../../components/ProviderIcons";
import { ChangeEmailForm } from "../../../../components/ChangeEmailForm";
import { ChangePasswordForm } from "../../../../components/ChangePasswordForm";


const LINK_ERROR_MESSAGES: Record<string, string> = {
  unverified_email: "That provider didn't confirm your email address, so we couldn't link it.",
  provider_already_linked: "You already have a different account linked for this provider.",
  account_already_linked: "That account is already linked to a different account.",
  oauth_cancelled: "Linking was cancelled.",
};

type Provider = "google" | "github";

type SocialAccount = {
  provider: Provider;
  email: string;
  created_at: string;
};

const ALL_PROVIDERS: Provider[] = ["google", "github"];

const PROVIDER_LABELS: Record<Provider, string> = {
  google: "Google",
  github: "GitHub",
};

const PROVIDER_ICONS: Record<Provider, ReactNode> = {
  google: <GoogleIcon />,
  github: <GitHubIcon className="h-5 w-5 fill-gray-900" />,
};

export default function AccountGeneralPage() {
  const auth = useAuth();
  const searchParams = useSearchParams();
  const [accounts, setAccounts] = useState<SocialAccount[] | null>(null);
  const [linkError, setLinkError] = useState<string | null>(
    LINK_ERROR_MESSAGES[searchParams.get("error") ?? ""] ?? null,
  );
  const [unlinkError, setUnlinkError] = useState<string | null>(null);
  const [accountsError, setAccountsError] = useState<string | null>(null);
  const [resetSent, setResetSent] = useState(false);
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const [deleteSent, setDeleteSent] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<SocialAccount[]>("/oauth/accounts/")
      .then(setAccounts)
      .catch(() => setAccountsError("Couldn't load your connected accounts. Please try again later."));
  }, []);

  async function sendPasswordResetLink() {
    if (auth.status !== "authenticated") return;

    await apiFetch("/users/password/reset/", {
      method: "POST",
      body: JSON.stringify({ email: auth.user.email }),
    });
    setResetSent(true);
  }

  async function sendDeleteAccountLink() {
    setDeleteError(null);

    try {
      await apiFetch("/users/delete/", { method: "POST" });
      setDeleteSent(true);
    } catch {
      setDeleteError("Something went wrong. Please try again.");
    }
  }

  async function unlink(provider: string) {
    setUnlinkError(null);

    try {
      await apiFetch(`/oauth/accounts/unlink/${provider}/`, { method: "DELETE" });
      setAccounts((prev) => prev?.filter((account) => account.provider !== provider) ?? null);
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setUnlinkError("You can't unlink your only sign-in method.");
      } else {
        setUnlinkError("Something went wrong. Please try again.");
      }
    }
  }

  if (auth.status !== "authenticated") {
    return null;
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-3">
        <h2 className="text-lg font-semibold tracking-tight">Account credentials</h2>
        <dl className="flex flex-col gap-4">
          <div className="flex flex-col gap-1">
            <dt className="text-sm text-gray-600">Email</dt>
            <dd className="font-medium">{auth.user.email}</dd>
          </div>
          <div className="flex flex-col gap-1">
            <dt className="text-sm text-gray-600">Password</dt>
            <dd className="font-medium">
              {auth.user.has_usable_password ? "Set" : "Not set (signed up via OAuth)"}
            </dd>
          </div>
        </dl>
      </div>

      {auth.user.has_usable_password ? (
        <div className="flex flex-col gap-3">
          <h2 className="text-lg font-semibold tracking-tight">Change email</h2>
          <ChangeEmailForm />
        </div>
      ) : (
        <div className="flex flex-col gap-2">
          <h2 className="text-lg font-semibold tracking-tight">Change email</h2>
          <p className="text-sm text-gray-600">
            You signed up with a connected account, so there&apos;s no password to confirm this
            change with. Set a password below first, then you&apos;ll be able to change your email.
          </p>
        </div>
      )}

      {auth.user.has_usable_password ? (
        <div className="flex flex-col gap-3">
          <h2 className="text-lg font-semibold tracking-tight">Change password</h2>
          <ChangePasswordForm />
        </div>
      ) : (
        <div className="flex flex-col gap-2">
          <h2 className="text-lg font-semibold tracking-tight">Change password</h2>
          <p className="text-sm text-gray-600">
            You signed up with a connected account, so there&apos;s no password to change. You can
            still set one by requesting a reset link here:
          </p>
          {resetSent ? (
            <p className="text-sm text-green-600">
              Check your email for a link to set your password.
            </p>
          ) : (
            <button
              type="button"
              onClick={sendPasswordResetLink}
              className="self-start text-sm font-medium text-gray-900 hover:underline"
            >
              Send me a link to set a password
            </button>
          )}
        </div>
      )}

      {accountsError && <p className="text-sm text-red-600">{accountsError}</p>}

      {accounts !== null && accounts.length > 0 && (
        <div className="flex flex-col gap-3">
          <h2 className="text-lg font-semibold tracking-tight">Connected accounts</h2>

          <ul className="flex flex-col gap-2">
            {accounts.map((account) => (
              <li
                key={account.provider}
                className="flex items-center justify-between rounded-lg border border-gray-300 px-4 py-2"
              >
                <span className="flex items-center gap-2">
                  {PROVIDER_ICONS[account.provider]}
                  <span className="flex flex-col">
                    <span className="font-medium">{PROVIDER_LABELS[account.provider]}</span>
                    <span className="text-sm text-gray-600">{account.email}</span>
                  </span>
                </span>
                <button
                  type="button"
                  onClick={() => unlink(account.provider)}
                  className="text-sm font-medium text-gray-600 transition-colors hover:text-gray-900"
                >
                  Unlink
                </button>
              </li>
            ))}
          </ul>

          {unlinkError && <p className="text-sm text-red-600">{unlinkError}</p>}
        </div>
      )}

      {accounts !== null && accounts.length < ALL_PROVIDERS.length && (
        <div className="flex flex-col gap-3">
          <h2 className="text-lg font-semibold tracking-tight">You can connect your account with</h2>

          <ul className="flex flex-col gap-2">
            {ALL_PROVIDERS.filter(
              (provider) => !accounts.some((account) => account.provider === provider),
            ).map((provider) => (
              <li
                key={provider}
                className="flex items-center justify-between rounded-lg border border-gray-300 px-4 py-2"
              >
                <span className="flex items-center gap-2 font-medium">
                  {PROVIDER_ICONS[provider]}
                  {PROVIDER_LABELS[provider]}
                </span>
                <a
                  href={`/api/oauth/${provider}/link/`}
                  onClick={() => setLinkError(null)}
                  className="text-sm font-medium text-gray-600 transition-colors hover:text-gray-900"
                >
                  Link
                </a>
              </li>
            ))}
          </ul>

          {linkError && <p className="text-sm text-red-600">{linkError}</p>}
        </div>
      )}

      {linkError && accounts !== null && accounts.length === ALL_PROVIDERS.length && (
        <p className="text-sm text-red-600">{linkError}</p>
      )}

      <div className="flex flex-col gap-3 border-t border-gray-200 pt-6">
        {deleteSent ? (
          <p className="text-sm text-gray-600">
            Check your email for a link to confirm deleting your account.
          </p>
        ) : confirmingDelete ? (
          <div className="flex flex-col gap-3">
            <p className="text-sm text-gray-600">
              We&apos;ll send a confirmation link to your email. Your account won&apos;t be deleted until
              you click it.
            </p>
            <div className="flex gap-3">
              <button
                type="button"
                onClick={sendDeleteAccountLink}
                className="rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-red-700"
              >
                Yes, send the confirmation link
              </button>
              <button
                type="button"
                onClick={() => setConfirmingDelete(false)}
                className="rounded-lg px-4 py-2 text-sm font-medium text-gray-600 transition-colors hover:text-gray-900"
              >
                Cancel
              </button>
            </div>
          </div>
        ) : (
          <button
            type="button"
            onClick={() => setConfirmingDelete(true)}
            className="self-start text-sm font-medium text-red-600 hover:underline"
          >
            Delete account
          </button>
        )}

        {deleteError && <p className="text-sm text-red-600">{deleteError}</p>}
      </div>
    </div>
  );
}
