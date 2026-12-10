import { useState, type FormEvent } from "react";
import { useAuth } from "../context/AuthContext";

export function ProfilePage() {
  const { user, saveProfile, logout } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  if (!user) return null;

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setStatusMsg(null);
    if (fullName.trim().length < 2) {
      setError("Display name must be at least 2 characters.");
      return;
    }
    setSaving(true);
    try {
      await saveProfile(fullName.trim());
      setStatusMsg("Profile updated.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to update profile.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <main id="main-content" className="flex-1 flex items-center justify-center p-6">
      <div className="w-full max-w-lg rounded-xl border border-[#262626] bg-[#090909] p-8 shadow-xl space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-semibold text-[#F5F5F5]">Your Profile</h1>
            <p className="text-sm text-[#71717A]">Manage your LostLens account details</p>
          </div>
          <button
            type="button"
            onClick={() => void logout()}
            className="rounded-lg border border-[#262626] px-3 py-1.5 text-sm text-[#A1A1AA] hover:bg-[#161616]"
          >
            Log out
          </button>
        </div>

        <dl className="grid grid-cols-2 gap-4 rounded-lg border border-[#262626] bg-[#111111] p-4 text-sm">
          <div>
            <dt className="text-[#71717A]">Email</dt>
            <dd className="mt-0.5 font-medium text-[#F5F5F5]">{user.email}</dd>
          </div>
          <div>
            <dt className="text-[#71717A]">Role</dt>
            <dd className="mt-0.5 font-medium text-[#F5F5F5]">{user.role}</dd>
          </div>
          <div>
            <dt className="text-[#71717A]">Campus</dt>
            <dd className="mt-0.5 font-medium text-[#F5F5F5]">{user.campus_id ?? "Unassigned"}</dd>
          </div>
          <div>
            <dt className="text-[#71717A]">Account Status</dt>
            <dd className="mt-0.5 font-medium text-emerald-400">{user.status}</dd>
          </div>
        </dl>

        {error && (
          <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-950/50 px-4 py-3 text-sm text-rose-300">
            {error}
          </div>
        )}
        {statusMsg && (
          <div className="rounded-lg border border-emerald-500/40 bg-emerald-950/50 px-4 py-3 text-sm text-emerald-300">
            {statusMsg}
          </div>
        )}

        <form onSubmit={handleSave} className="space-y-4">
          <div>
            <label htmlFor="profile-name" className="block text-sm font-medium text-[#A1A1AA]">
              Display name
            </label>
            <input
              id="profile-name"
              type="text"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
            />
          </div>
          <button
            type="submit"
            disabled={saving}
            className="rounded-lg bg-[#F5F5F5] px-4 py-2 text-sm font-medium text-[#050505] hover:bg-[#E5E5E5] disabled:opacity-50"
          >
            {saving ? "Saving..." : "Save changes"}
          </button>
        </form>
      </div>
    </main>
  );
}
