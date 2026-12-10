import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  createClaim,
  getFoundReport,
  getLostReport,
  getReportIntelligence,
  listReportMatches,
  reportImageUrl,
  runReportMatching,
  triggerReportIntelligence,
  updateFoundReport,
  updateLostReport,
  type FoundReportPublic,
  type IntelligencePublicResponse,
  type LostReportPublic,
  type MatchCandidatePublic,
} from "../api/client";
import { categoryLabel } from "../constants/categories";

const MATCH_STATUS_LABELS: Record<string, string> = {
  potential_match: "Potential match",
  strong_candidate: "Strong candidate",
  under_review: "Under review",
  dismissed: "Dismissed",
  resolved: "Resolved",
  pending: "Potential match",
};

export function ReportDetailPage() {
  const { type, id } = useParams<{ type: "lost" | "found"; id: string }>();
  const navigate = useNavigate();
  const [report, setReport] = useState<LostReportPublic | FoundReportPublic | null>(null);
  const [intel, setIntel] = useState<IntelligencePublicResponse | null>(null);
  const [matches, setMatches] = useState<MatchCandidatePublic[]>([]);
  const [matchesLoading, setMatchesLoading] = useState(false);
  const [matchesError, setMatchesError] = useState<string | null>(null);
  const [claimingMatchId, setClaimingMatchId] = useState<string | null>(null);
  const [claimMarks, setClaimMarks] = useState("");
  const [claimIdent, setClaimIdent] = useState("");
  const [claimOrigin, setClaimOrigin] = useState("");
  const [claimError, setClaimError] = useState<string | null>(null);
  const [claimBusy, setClaimBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [updating, setUpdating] = useState(false);

  useEffect(() => {
    if (!id || (type !== "lost" && type !== "found")) return;
    let active = true;
    setLoading(true);
    const req = type === "lost" ? getLostReport(id) : getFoundReport(id);
    req
      .then((res) => {
        if (active) setReport(res);
        if (res.is_owner) {
          setMatchesLoading(true);
          listReportMatches(type, id)
            .then((mRes) => {
              if (active) setMatches(mRes.items);
            })
            .catch((err: unknown) => {
              if (active) setMatchesError(err instanceof Error ? err.message : "Unable to load matches.");
            })
            .finally(() => {
              if (active) setMatchesLoading(false);
            });
        }
        return getReportIntelligence(type, id).catch(() => null);
      })
      .then((intelRes) => {
        if (active && intelRes) setIntel(intelRes);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load report.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [type, id]);

  async function handleSubmitClaim(e: FormEvent, matchId: string) {
    e.preventDefault();
    setClaimError(null);
    if (claimIdent.trim().length < 5) {
      setClaimError("Please enter at least 5 characters describing identifying characteristics.");
      return;
    }
    setClaimBusy(true);
    try {
      await createClaim({
        match_id: matchId,
        evidence: {
          identifying_characteristics: claimIdent.trim(),
          distinguishing_marks: claimMarks.trim() || null,
          purchase_or_origin_info: claimOrigin.trim() || null,
        },
      });
      navigate("/claims");
    } catch (err: unknown) {
      setClaimError(err instanceof Error ? err.message : "Failed to submit claim.");
    } finally {
      setClaimBusy(false);
    }
  }

  async function handleCloseReport() {
    if (!report || !id || (type !== "lost" && type !== "found")) return;
    if (!window.confirm("Are you sure you want to close this report?")) return;
    setUpdating(true);
    try {
      const updated =
        type === "lost"
          ? await updateLostReport(id, { status: "closed" })
          : await updateFoundReport(id, { status: "closed" });
      setReport(updated);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to close report.");
    } finally {
      setUpdating(false);
    }
  }

  if (loading) {
    return <div className="p-8 text-sm text-[#71717A]">Loading report details...</div>;
  }
  if (error || !report) {
    return (
      <div role="alert" className="mx-auto max-w-2xl p-8 text-sm text-rose-300">
        {error ?? "Report not found."}
      </div>
    );
  }

  const location = "last_seen_location" in report ? report.last_seen_location : report.found_location;
  const eventDate = "last_seen_at" in report ? report.last_seen_at : report.found_at;

  return (
    <div className="mx-auto w-full max-w-3xl px-6 py-8">
      <div className="rounded-xl border border-[#262626] bg-[#090909] p-8 space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <span className="text-xs font-medium uppercase tracking-wider text-[#F5F5F5]">
              {type} • {categoryLabel(report.category)}
            </span>
            <h1 className="mt-1 text-2xl font-semibold text-[#F5F5F5]">{report.title}</h1>
          </div>
          <span className="rounded-full border border-[#262626] px-3 py-1 text-xs text-[#F5F5F5]">
            Status: {report.status}
          </span>
        </div>

        <p className="text-sm text-[#A1A1AA] whitespace-pre-line">{report.description}</p>

        <dl className="grid gap-4 sm:grid-cols-2 rounded-lg border border-[#262626] bg-[#111111] p-4 text-sm">
          <div>
            <dt className="text-[#71717A]">Color</dt>
            <dd className="text-[#F5F5F5]">{report.color}</dd>
          </div>
          <div>
            <dt className="text-[#71717A]">Brand</dt>
            <dd className="text-[#F5F5F5]">{report.brand ?? "Unspecified"}</dd>
          </div>
          <div>
            <dt className="text-[#71717A]">Approximate Location</dt>
            <dd className="text-[#F5F5F5]">{location}</dd>
          </div>
          <div>
            <dt className="text-[#71717A]">Date &amp; Time</dt>
            <dd className="text-[#F5F5F5]">{new Date(eventDate).toLocaleString()}</dd>
          </div>
        </dl>

        {report.images.length > 0 && (
          <div className="grid gap-3 sm:grid-cols-2">
            {report.images.map((img) => (
              <img
                key={img.id}
                src={reportImageUrl(img.id)}
                alt={report.title}
                className="h-56 w-full rounded-lg border border-[#262626] object-cover"
              />
            ))}
          </div>
        )}

        {report.is_owner && report.status !== "closed" && (
          <div className="pt-2 flex flex-wrap gap-3">
            <button
              type="button"
              onClick={() => {
                if (!id || (type !== "lost" && type !== "found")) return;
                void triggerReportIntelligence(type, id).then(setIntel).catch(() => {});
              }}
              className="rounded-lg border border-[#262626] bg-[#161616] px-4 py-2 text-sm text-[#A1A1AA] hover:bg-[#262626]"
            >
              Run AI Analysis
            </button>
            <button
              type="button"
              onClick={() => {
                if (!id || (type !== "lost" && type !== "found")) return;
                setMatchesLoading(true);
                setMatchesError(null);
                void runReportMatching(type, id)
                  .then((mRes) => setMatches(mRes.items))
                  .catch((err: unknown) =>
                    setMatchesError(err instanceof Error ? err.message : "Matching failed.")
                  )
                  .finally(() => setMatchesLoading(false));
              }}
              className="rounded-lg border border-[#262626] bg-[#161616] px-4 py-2 text-sm text-[#F5F5F5] hover:bg-[#262626]"
            >
              Find Potential Matches
            </button>
            <button
              type="button"
              disabled={updating}
              onClick={() => void handleCloseReport()}
              className="rounded-lg border border-rose-500/40 bg-rose-950/40 px-4 py-2 text-sm text-rose-300 hover:bg-rose-950/70 disabled:opacity-50"
            >
              {updating ? "Closing..." : "Close Report"}
            </button>
          </div>
        )}

        {intel && (
          <section className="rounded-lg border border-[#262626] bg-[#111111] p-4 space-y-2 text-sm">
            <div className="flex items-center justify-between">
              <h2 className="font-medium text-[#F5F5F5]">AI-detected characteristics</h2>
              <span className="text-xs text-[#71717A]">Status: {intel.analysis_status}</span>
            </div>
            {intel.analysis_status === "failed" && (
              <p className="text-xs text-rose-300">{intel.error_message ?? "Analysis failed."}</p>
            )}
            {intel.vision_attributes && (
              <p className="text-xs text-[#A1A1AA]">
                Vision: {intel.vision_attributes.item_type} ({intel.vision_attributes.main_colors.join(", ")})
              </p>
            )}
            {intel.description_attributes && (
              <p className="text-xs text-[#A1A1AA]">
                Description: {intel.description_attributes.item_type} —{" "}
                {intel.description_attributes.distinctive_characteristics.join(", ")}
              </p>
            )}
          </section>
        )}

        {report.is_owner && (
          <section className="rounded-lg border border-[#262626] bg-[#111111] p-4 space-y-3 text-sm">
            <div className="flex items-center justify-between">
              <h2 className="font-medium text-[#F5F5F5]">Potential Matches</h2>
              <span className="text-xs text-[#71717A]">{matches.length} found</span>
            </div>
            {matchesLoading && <p className="text-xs text-[#71717A]">Searching for potential matches...</p>}
            {matchesError && (
              <p role="alert" className="text-xs text-rose-300">
                {matchesError}
              </p>
            )}
            {!matchesLoading && !matchesError && matches.length === 0 && (
              <p className="text-xs text-[#71717A]">
                No potential matches found yet. Try running matching again later as new reports arrive.
              </p>
            )}
            <div className="space-y-3">
              {matches.map((m) => (
                <div key={m.id} className="rounded-lg border border-[#262626] bg-[#111111] p-3 space-y-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-medium text-[#F5F5F5]">
                      {MATCH_STATUS_LABELS[m.status] ?? m.status}
                    </span>
                    <span className="text-xs text-[#71717A]">
                      Similarity: {Math.round(m.overall_rank_score * 100)}%
                    </span>
                  </div>
                  {m.candidate_report && (
                    <Link
                      to={`/reports/${m.candidate_report.report_type}/${m.candidate_report.id}`}
                      className="block text-sm font-medium text-[#F5F5F5] hover:text-[#A1A1AA]"
                    >
                      {m.candidate_report.title} ({m.candidate_report.location})
                    </Link>
                  )}
                  <p className="text-xs text-[#A1A1AA]">{m.explanation}</p>
                  {type === "lost" && !["dismissed", "resolved"].includes(m.status) && (
                    <div className="pt-2">
                      {claimingMatchId === m.id ? (
                        <form onSubmit={(e) => void handleSubmitClaim(e, m.id)} className="space-y-2 border-t border-[#262626] pt-3">
                          {claimError && (
                            <p role="alert" className="text-xs text-rose-300">
                              {claimError}
                            </p>
                          )}
                          <textarea
                            rows={2}
                            value={claimIdent}
                            onChange={(e) => setClaimIdent(e.target.value)}
                            placeholder="Private identifying characteristics (contents, engraving, sticker details)..."
                            className="w-full rounded border border-[#262626] bg-[#111111] px-2.5 py-1.5 text-xs text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
                          />
                          <input
                            type="text"
                            value={claimMarks}
                            onChange={(e) => setClaimMarks(e.target.value)}
                            placeholder="Distinguishing marks or wear (optional)"
                            className="w-full rounded border border-[#262626] bg-[#111111] px-2.5 py-1.5 text-xs text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
                          />
                          <input
                            type="text"
                            value={claimOrigin}
                            onChange={(e) => setClaimOrigin(e.target.value)}
                            placeholder="Approximate purchase/origin details (optional)"
                            className="w-full rounded border border-[#262626] bg-[#111111] px-2.5 py-1.5 text-xs text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
                          />
                          <div className="flex gap-2">
                            <button
                              type="submit"
                              disabled={claimBusy}
                              className="rounded bg-[#F5F5F5] px-3 py-1 text-xs font-medium text-[#050505] hover:bg-[#E5E5E5] disabled:opacity-50"
                            >
                              {claimBusy ? "Submitting..." : "Submit Ownership Claim"}
                            </button>
                            <button
                              type="button"
                              onClick={() => setClaimingMatchId(null)}
                              className="rounded border border-[#262626] px-3 py-1 text-xs text-[#A1A1AA]"
                            >
                              Cancel
                            </button>
                          </div>
                        </form>
                      ) : (
                        <button
                          type="button"
                          onClick={() => {
                            setClaimingMatchId(m.id);
                            setClaimError(null);
                          }}
                          className="rounded border border-[#262626] bg-[#161616] px-3 py-1 text-xs text-[#A1A1AA] hover:bg-[#262626]"
                        >
                          Claim This Item
                        </button>
                      )}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </section>
        )}
      </div>
    </div>
  );
}
