import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { adminListRecoveries, updateRecoveryStatus, type RecoveryCasePublic } from "../api/client";

export function AdminRecoveryPage() {
  const [cases, setCases] = useState<RecoveryCasePublic[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    adminListRecoveries(statusFilter || undefined)
      .then((res) => {
        if (active) setCases(res);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load admin recovery cases.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [statusFilter]);

  async function handleResolve(id: string, status: "completed" | "cancelled" | "coordination_pending") {
    try {
      const updated = await updateRecoveryStatus(id, {
        status,
        reason: `Administrator dispute resolution: ${status}`,
      });
      setCases((prev) => prev.map((c) => (c.id === id ? updated : c)));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Resolution failed.");
    }
  }

  return (
    <div className="mx-auto w-full max-w-5xl px-6 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-semibold text-[#F5F5F5]">Administrator Recovery Management</h1>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5]"
        >
          <option value="">All statuses</option>
          <option value="initiated">Initiated</option>
          <option value="coordination_pending">Coordination Pending</option>
          <option value="handover_scheduled">Handover Scheduled</option>
          <option value="handover_in_progress">Handover In Progress</option>
          <option value="disputed">Disputed</option>
          <option value="completed">Completed</option>
          <option value="cancelled">Cancelled</option>
        </select>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-950/50 px-4 py-3 text-sm text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <p className="text-sm text-[#71717A]">Loading campus recovery cases...</p>
      ) : cases.length === 0 ? (
        <div className="rounded-xl border border-[#262626] bg-[#090909] p-8 text-center text-sm text-[#71717A]">
          No recovery cases match this filter.
        </div>
      ) : (
        <div className="space-y-3">
          {cases.map((c) => (
            <div key={c.id} className="rounded-xl border border-[#262626] bg-[#090909] p-5 flex flex-wrap items-center justify-between gap-4">
              <div>
                <Link to={`/recovery/${c.id}`} className="text-sm font-medium text-[#F5F5F5] hover:text-[#A1A1AA]">
                  Recovery #{c.id.slice(0, 8)} • {c.status.replace(/_/g, " ")}
                </Link>
                <p className="mt-1 text-xs text-[#71717A]">
                  Campus: {c.campus_id ?? "Unassigned"} • Confirmations: {c.confirmations.length}
                </p>
              </div>
              {c.status === "disputed" && (
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => void handleResolve(c.id, "coordination_pending")}
                    className="rounded border border-[#262626] bg-[#111111] px-3 py-1 text-xs text-[#F5F5F5] hover:bg-[#161616]"
                  >
                    Resume Coordination
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleResolve(c.id, "completed")}
                    className="rounded bg-emerald-600 px-3 py-1 text-xs text-[#F5F5F5]"
                  >
                    Resolve Completed
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleResolve(c.id, "cancelled")}
                    className="rounded bg-rose-600 px-3 py-1 text-xs text-[#F5F5F5]"
                  >
                    Cancel Case
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
