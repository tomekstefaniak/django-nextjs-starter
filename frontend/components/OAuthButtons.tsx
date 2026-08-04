import { GitHubIcon, GoogleIcon } from "./ProviderIcons";


export function OAuthButtons() {
  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center gap-3 text-sm text-gray-500">
        <div className="h-px flex-1 bg-gray-200" />
        <span>Or continue with</span>
        <div className="h-px flex-1 bg-gray-200" />
      </div>

      <a
        href="/api/oauth/google/login/"
        className="flex items-center justify-center gap-3 rounded-lg bg-gray-900 px-4 py-2 font-medium text-white transition-colors hover:bg-gray-700"
      >
        <GoogleIcon />
        Google
      </a>
      <a
        href="/api/oauth/github/login/"
        className="flex items-center justify-center gap-3 rounded-lg bg-gray-900 px-4 py-2 font-medium text-white transition-colors hover:bg-gray-700"
      >
        <GitHubIcon />
        GitHub
      </a>
    </div>
  );
}
