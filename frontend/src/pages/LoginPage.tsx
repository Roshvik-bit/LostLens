import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { AuthLoadingScreen } from "../components/AuthLoadingScreen";
import { useAuth } from "../context/AuthContext";

function resolveSafeRedirect(state: unknown): string {
  if (!state || typeof state !== "object" || !("from" in state)) {
    return "/dashboard";
  }
  const from = (state as { from?: { pathname?: string; search?: string } }).from;
  const pathname = from?.pathname ?? "";
  if (
    !pathname.startsWith("/") ||
    pathname.startsWith("//") ||
    pathname === "/" ||
    pathname === "/login" ||
    pathname === "/register"
  ) {
    return "/dashboard";
  }
  return `${pathname}${from?.search ?? ""}`;
}

export function LoginPage() {
  const { authStatus, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const redirectTarget = resolveSafeRedirect(location.state);

  if (authStatus === "loading") {
    return <AuthLoadingScreen />;
  }

  if (authStatus === "authenticated") {
    return <Navigate to={redirectTarget} replace />;
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (!email.trim() || !password) {
      setError("Email and password are required.");
      return;
    }
    setSubmitting(true);
    try {
      const signedInUser = await login(email.trim(), password);
      if (signedInUser && signedInUser.status === "active") {
        navigate(redirectTarget, { replace: true });
      } else {
        setError("Account verification or activation is required before accessing the dashboard.");
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Login failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main id="main-content" className="flex-1 flex items-center justify-center p-6">
      <div className="w-full max-w-md rounded-xl border border-[#262626] bg-[#090909] p-8 shadow-xl">
        <h1 className="text-2xl font-semibold text-[#F5F5F5]">Sign in to LostLens</h1>
        <p className="mt-1 text-sm text-[#71717A]">Lost less. Found faster.</p>

        {error && (
          <div role="alert" className="mt-4 rounded-lg border border-rose-500/40 bg-rose-950/50 px-4 py-3 text-sm text-rose-300">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-4" noValidate>
          <div>
            <label htmlFor="login-email" className="block text-sm font-medium text-[#A1A1AA]">
              Email address
            </label>
            <input
              id="login-email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
              placeholder="you@campus.edu"
            />
          </div>

          <div>
            <label htmlFor="login-password" className="block text-sm font-medium text-[#A1A1AA]">
              Password
            </label>
            <input
              id="login-password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-[#F5F5F5] px-4 py-2.5 text-sm font-medium text-[#050505] hover:bg-[#E5E5E5] disabled:opacity-50"
          >
            {submitting ? "Signing in..." : "Sign in"}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-[#71717A]">
          Need an account?{" "}
          <Link to="/register" className="text-[#F5F5F5] hover:text-[#A1A1AA]">
            Create one
          </Link>
        </p>
      </div>
    </main>
  );
}
