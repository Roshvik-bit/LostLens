import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { AuthLoadingScreen } from "../components/AuthLoadingScreen";
import { useAuth } from "../context/AuthContext";

export function RegisterPage() {
  const { authStatus, register } = useAuth();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [campusId, setCampusId] = useState("");
  const [infoMessage, setInfoMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (authStatus === "loading") {
    return <AuthLoadingScreen />;
  }

  if (authStatus === "authenticated") {
    return <Navigate to="/dashboard" replace />;
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setInfoMessage(null);

    if (fullName.trim().length < 2) {
      setError("Display name must be at least 2 characters.");
      return;
    }
    if (!email.includes("@")) {
      setError("Please enter a valid email address.");
      return;
    }
    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await register({
        full_name: fullName.trim(),
        email: email.trim(),
        password,
        campus_id: campusId.trim() || null,
      });
      if (res.user && res.user.status === "active") {
        navigate("/dashboard", { replace: true });
      } else {
        setInfoMessage(res.message || "Registration received. Please verify your account to continue.");
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Registration failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main id="main-content" className="flex-1 flex items-center justify-center p-6">
      <div className="w-full max-w-md rounded-xl border border-[#262626] bg-[#090909] p-8 shadow-xl">
        <h1 className="text-2xl font-semibold text-[#F5F5F5]">Create your LostLens account</h1>
        <p className="mt-1 text-sm text-[#71717A]">Lost less. Found faster.</p>

        {error && (
          <div role="alert" className="mt-4 rounded-lg border border-rose-500/40 bg-rose-950/50 px-4 py-3 text-sm text-rose-300">
            {error}
          </div>
        )}
        {infoMessage && (
          <div role="status" className="mt-4 rounded-lg border border-[#262626] bg-[#111111] px-4 py-3 text-sm text-[#F5F5F5]">
            {infoMessage}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-4" noValidate>
          <div>
            <label htmlFor="reg-name" className="block text-sm font-medium text-[#A1A1AA]">
              Display name
            </label>
            <input
              id="reg-name"
              type="text"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
              placeholder="Alex Rivera"
            />
          </div>

          <div>
            <label htmlFor="reg-email" className="block text-sm font-medium text-[#A1A1AA]">
              Email address
            </label>
            <input
              id="reg-email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
              placeholder="you@campus.edu"
            />
          </div>

          <div>
            <label htmlFor="reg-password" className="block text-sm font-medium text-[#A1A1AA]">
              Password
            </label>
            <input
              id="reg-password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
              placeholder="Minimum 8 characters"
            />
          </div>

          <div>
            <label htmlFor="reg-campus" className="block text-sm font-medium text-[#A1A1AA]">
              Campus ID (optional)
            </label>
            <input
              id="reg-campus"
              type="text"
              value={campusId}
              onChange={(e) => setCampusId(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
              placeholder="e.g. main-campus"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-[#F5F5F5] px-4 py-2.5 text-sm font-medium text-[#050505] hover:bg-[#E5E5E5] disabled:opacity-50"
          >
            {submitting ? "Creating account..." : "Create account"}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-[#71717A]">
          Already have an account?{" "}
          <Link to="/login" className="text-[#F5F5F5] hover:text-[#A1A1AA]">
            Sign in
          </Link>
        </p>
      </div>
    </main>
  );
}
