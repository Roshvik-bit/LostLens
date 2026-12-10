import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import {
  createRecoveryCase,
  listMyClaims,
  submitClaimAdditionalInfo,
  withdrawClaim,
  type ClaimPublic,
} from "../api/client";

const CLAIM_NEXT_STEPS: Record<string, string> = {
  submitted: "Waiting for an authorized campus administrator to review your ownership evidence.",
  under_review: "Your evidence is actively under administrator review.",
  additional_information_required: "Action needed: provide the requested additional ownership details below.",
  approved: "Your ownership claim has been approved! Watch your notifications for handover instructions.",
  rejected: "This claim was rejected. Review the administrator's notes below.",
  withdrawn: "You withdrew this claim.",
};

export function ClaimsPage() {
  const navigate = useNavigate();
  const [claims, setClaims] = useState<ClaimPublic[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [infoText, setInfoText] = useState<Record<string, string>>({});
  const [busyId, setBusyId] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    listMyClaims()
      .then((res) => {
        if (active) setClaims(res);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load claims.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleSubmitInfo(e: FormEvent, claimId: string) {
    e.preventDefault();
    const text = (infoText[claimId] ?? "").trim();
    if (text.length < 5) {
      setError("Please enter at least 5 characters of additional details.");
      return;
    }
    setBusyId(claimId);
    setError(null);
    try {
      const updated = await submitClaimAdditionalInfo(claimId, text);
      setClaims((prev) => prev.map((c) => (c.id === claimId ? updated : c)));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to submit additional information.");
    } finally {
      setBusyId(null);
    }
  }

  async function handleWithdraw(claimId: string) {
    if (!window.confirm("Are you sure you want to withdraw this claim?")) return;
    setBusyId(claimId);
    setError(null);
    try {
      const updated = await withdrawClaim(claimId);
      setClaims((prev) => prev.map((c) => (c.id === claimId ? updated : c)));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to withdraw claim.");
    } finally {
      setBusyId(null);
    }
  }

  if (loading) return <div className="p-8 text-sm text-[#71717A]">Loading your claims...</div>;

  return (
    <div className="mx-auto w-full max-w-4xl px-6 py-8 space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#F5F5F5]">My Ownership Claims</h1>
        <p className="mt-1 text-sm text-[#71717A]">
          Track verification progress, respond to administrator requests, or withdraw active claims.
        </p>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-950/50 px-4 py-3 text-sm text-rose-300">
          {error}
        </div>
      )}

      {claims.length === 0 ? (
        <div className="rounded-xl border border-[#262626] bg-[#090909] p-8 text-center text-sm text-[#71717A]">
          You have not submitted any ownership claims yet. Open a Lost Report to review potential matches and submit a claim.
        </div>
      ) : (
        <div className="space-y-4">
          {claims.map((c) => (
            <div key={c.id} className="rounded-xl border border-[#262626] bg-[#090909] p-6 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-medium uppercase tracking-wider text-[#F5F5F5]">
                  Claim #{c.id.slice(0, 8)}
                </span>
                <span className="rounded-full border border-[#262626] px-3 py-0.5 text-xs text-[#F5F5F5]">
                  {c.status.replace(/_/g, " ")}
                </span>
              </div>

              <p className="text-sm text-[#A1A1AA]">
                {CLAIM_NEXT_STEPS[c.status] ?? "Claim status updated."}
              </p>

              {c.review_notes && (
                <p className="text-xs text-[#71717A]">Administrator notes: {c.review_notes}</p>
              )}

              {c.status === "additional_information_required" && (
                <form onSubmit={(e) => void handleSubmitInfo(e, c.id)} className="space-y-2 pt-2">
                  <p className="text-xs font-medium text-amber-300">
                    Requested details: {c.additional_info_request}
                  </p>
                  <textarea
                    rows={3}
                    value={infoText[c.id] ?? ""}
                    onChange={(e) => setInfoText((prev) => ({ ...prev, [c.id]: e.target.value }))}
                    placeholder="Provide additional ownership details..."
                    className="w-full rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
                  />
                  <button
                    type="submit"
                    disabled={busyId === c.id}
                    className="rounded-lg bg-[#F5F5F5] px-4 py-1.5 text-xs font-medium text-[#050505] hover:bg-[#E5E5E5] disabled:opacity-50"
                  >
                    Submit Additional Details
                  </button>
                </form>
              )}

              {c.status === "approved" && (
                <div className="pt-1">
                  <button
                    type="button"
                    disabled={busyId === c.id}
                    onClick={() => {
                      setBusyId(c.id);
                      void createRecoveryCase(c.id)
                        .then((r) => navigate(`/recovery/${r.id}`))
                        .catch((err: unknown) => {
                          setError(err instanceof Error ? err.message : "Could not open recovery case.");
                          navigate("/recovery");
                        })
                        .finally(() => setBusyId(null));
                    }}
                    className="rounded-lg bg-[#F5F5F5] px-4 py-1.5 text-xs font-medium text-[#050505] hover:bg-[#E5E5E5] disabled:opacity-50"
                  >
                    Coordinate Item Recovery
                  </button>
                </div>
              )}

              {["submitted", "under_review", "additional_information_required"].includes(c.status) && (
                <div className="pt-1">
                  <button
                    type="button"
                    disabled={busyId === c.id}
                    onClick={() => void handleWithdraw(c.id)}
                    className="rounded border border-[#262626] px-3 py-1 text-xs text-[#A1A1AA] hover:bg-[#161616] disabled:opacity-50"
                  >
                    Withdraw Claim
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
