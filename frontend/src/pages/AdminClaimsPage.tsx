import { useEffect, useState } from "react";
import { adminListClaims, adminReviewClaim, type ClaimAdminView } from "../api/client";

export function AdminClaimsPage() {
  const [claims, setClaims] = useState<ClaimAdminView[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [infoPrompt, setInfoPrompt] = useState<Record<string, string>>({});
  const [busyId, setBusyId] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    adminListClaims()
      .then((res) => {
        if (active) setClaims(res);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load admin claims.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleReview(
    claimId: string,
    decision: "under_review" | "additional_information_required" | "approved" | "rejected"
  ) {
    const reviewNotes = (notes[claimId] ?? "").trim();
    if (reviewNotes.length < 3) {
      setError("Please enter documented review notes (at least 3 characters).");
      return;
    }
    setBusyId(claimId);
    setError(null);
    try {
      const updated = await adminReviewClaim(claimId, {
        decision,
        review_notes: reviewNotes,
        additional_info_request:
          decision === "additional_information_required" ? (infoPrompt[claimId] ?? "").trim() : null,
      });
      setClaims((prev) => prev.map((c) => (c.id === claimId ? updated : c)));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Review action failed.");
    } finally {
      setBusyId(null);
    }
  }

  if (loading) return <div className="p-8 text-sm text-[#71717A]">Loading claims queue...</div>;

  return (
    <div className="mx-auto w-full max-w-5xl px-6 py-8 space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#F5F5F5]">Administrator Claim Review</h1>
        <p className="mt-1 text-sm text-[#71717A]">
          Review ownership claims within your authorized campus scope.
        </p>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-950/50 px-4 py-3 text-sm text-rose-300">
          {error}
        </div>
      )}

      {claims.length === 0 ? (
        <div className="rounded-xl border border-[#262626] bg-[#090909] p-8 text-center text-sm text-[#71717A]">
          No claims found in your campus queue.
        </div>
      ) : (
        <div className="space-y-4">
          {claims.map((c) => (
            <div key={c.id} className="rounded-xl border border-[#262626] bg-[#090909] p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="text-xs font-medium uppercase tracking-wider text-[#F5F5F5]">
                    Claim #{c.id.slice(0, 8)} • Campus: {c.campus_id ?? "Unassigned"}
                  </span>
                  {c.verification_result && (
                    <p className="mt-1 text-xs text-[#A1A1AA]">{c.verification_result.summary}</p>
                  )}
                </div>
                <span className="rounded-full border border-[#262626] px-3 py-0.5 text-xs text-[#F5F5F5]">
                  {c.status.replace(/_/g, " ")}
                </span>
              </div>

              {c.evidence_summary && (
                <div className="rounded-lg border border-[#262626] bg-[#111111] p-3 text-xs text-[#A1A1AA] space-y-1">
                  <p>
                    <strong className="text-[#F5F5F5]">Identifying characteristics:</strong>{" "}
                    {c.evidence_summary.identifying_characteristics}
                  </p>
                  {c.evidence_summary.distinguishing_marks && (
                    <p>
                      <strong className="text-[#F5F5F5]">Distinguishing marks:</strong>{" "}
                      {c.evidence_summary.distinguishing_marks}
                    </p>
                  )}
                  {c.evidence_summary.purchase_or_origin_info && (
                    <p>
                      <strong className="text-[#F5F5F5]">Origin/Purchase info:</strong>{" "}
                      {c.evidence_summary.purchase_or_origin_info}
                    </p>
                  )}
                  {c.additional_info_response && (
                    <p>
                      <strong className="text-amber-300">Claimant follow-up:</strong> {c.additional_info_response}
                    </p>
                  )}
                </div>
              )}

              {!["approved", "rejected", "withdrawn"].includes(c.status) && (
                <div className="space-y-3 pt-1">
                  <input
                    type="text"
                    value={notes[c.id] ?? ""}
                    onChange={(e) => setNotes((prev) => ({ ...prev, [c.id]: e.target.value }))}
                    placeholder="Documented review reason (required)..."
                    className="w-full rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
                  />
                  <input
                    type="text"
                    value={infoPrompt[c.id] ?? ""}
                    onChange={(e) => setInfoPrompt((prev) => ({ ...prev, [c.id]: e.target.value }))}
                    placeholder="Question for claimant (only needed if requesting more info)..."
                    className="w-full rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
                  />
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      disabled={busyId === c.id}
                      onClick={() => void handleReview(c.id, "under_review")}
                      className="rounded-lg border border-[#262626] px-3 py-1.5 text-xs text-[#F5F5F5] hover:bg-[#161616]"
                    >
                      Mark Under Review
                    </button>
                    <button
                      type="button"
                      disabled={busyId === c.id}
                      onClick={() => void handleReview(c.id, "additional_information_required")}
                      className="rounded-lg border border-amber-500/40 bg-amber-950/30 px-3 py-1.5 text-xs text-amber-300 hover:bg-amber-950/60"
                    >
                      Request Info
                    </button>
                    <button
                      type="button"
                      disabled={busyId === c.id}
                      onClick={() => void handleReview(c.id, "approved")}
                      className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-[#F5F5F5] hover:bg-emerald-500"
                    >
                      Approve Claim
                    </button>
                    <button
                      type="button"
                      disabled={busyId === c.id}
                      onClick={() => void handleReview(c.id, "rejected")}
                      className="rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-medium text-[#F5F5F5] hover:bg-rose-500"
                    >
                      Reject Claim
                    </button>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
