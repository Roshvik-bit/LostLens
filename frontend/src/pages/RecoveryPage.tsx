import { useEffect, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import {
  confirmHandover,
  disputeRecovery,
  getRecoveryCase,
  listMyRecoveries,
  proposeArrangement,
  respondArrangement,
  updateRecoveryStatus,
  type RecoveryCasePublic,
} from "../api/client";
import { useAuth } from "../context/AuthContext";

export function RecoveryPage() {
  const { id } = useParams<{ id?: string }>();
  const { user } = useAuth();
  const [cases, setCases] = useState<RecoveryCasePublic[]>([]);
  const [activeCase, setActiveCase] = useState<RecoveryCasePublic | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [point, setPoint] = useState("");
  const [windowText, setWindowText] = useState("");
  const [notes, setNotes] = useState("");
  const [disputeReason, setDisputeReason] = useState("");
  const [cancelReason, setCancelReason] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    if (id) {
      getRecoveryCase(id)
        .then((res) => {
          if (active) setActiveCase(res);
        })
        .catch((err: unknown) => {
          if (active) setError(err instanceof Error ? err.message : "Failed to load recovery case.");
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    } else {
      listMyRecoveries()
        .then((res) => {
          if (active) setCases(res);
        })
        .catch((err: unknown) => {
          if (active) setError(err instanceof Error ? err.message : "Failed to load recovery cases.");
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    }
    return () => {
      active = false;
    };
  }, [id]);

  async function handlePropose(e: FormEvent) {
    e.preventDefault();
    if (!activeCase) return;
    if (point.trim().length < 3 || windowText.trim().length < 3) {
      setError("Enter a safe campus handover location and time window.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const updated = await proposeArrangement(activeCase.id, {
        handover_point: point.trim(),
        scheduled_window: windowText.trim(),
        notes: notes.trim() || null,
      });
      setActiveCase(updated);
      setPoint("");
      setWindowText("");
      setNotes("");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not propose arrangement.");
    } finally {
      setBusy(false);
    }
  }

  async function handleConfirmHandover() {
    if (!activeCase) return;
    if (!window.confirm("Confirm that the item handover is taking place or completed?")) return;
    setBusy(true);
    setError(null);
    try {
      const updated = await confirmHandover(activeCase.id, "Confirmed via LostLens UI.");
      setActiveCase(updated);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not confirm handover.");
    } finally {
      setBusy(false);
    }
  }

  async function handleRespondArrangement(
    arrangementId: string,
    decision: "accepted" | "change_requested" | "declined",
    responseNote?: string,
  ) {
    if (!activeCase) return;
    setBusy(true);
    setError(null);
    try {
      const updated = await respondArrangement(activeCase.id, arrangementId, {
        decision,
        response_note: responseNote,
      });
      setActiveCase(updated);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not update arrangement.");
    } finally {
      setBusy(false);
    }
  }

  async function handleDispute(e: FormEvent) {
    e.preventDefault();
    if (!activeCase || disputeReason.trim().length < 5) {
      setError("Please describe the issue (at least 5 characters).");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const updated = await disputeRecovery(activeCase.id, disputeReason.trim());
      setActiveCase(updated);
      setDisputeReason("");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not report dispute.");
    } finally {
      setBusy(false);
    }
  }

  if (loading) return <div className="p-8 text-sm text-[#71717A]">Loading recovery coordination...</div>;

  if (!id) {
    return (
      <div className="mx-auto w-full max-w-4xl px-6 py-8 space-y-6">
        <h1 className="text-2xl font-semibold text-[#F5F5F5]">Item Recovery Coordination</h1>
        {error && (
          <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-950/50 px-4 py-3 text-sm text-rose-300">
            {error}
          </div>
        )}
        {cases.length === 0 ? (
          <div className="rounded-xl border border-[#262626] bg-[#090909] p-8 text-center text-sm text-[#71717A]">
            No active recovery cases yet. Once an ownership claim is approved, you can coordinate handover here.
          </div>
        ) : (
          <div className="space-y-3">
            {cases.map((c) => (
              <Link
                key={c.id}
                to={`/recovery/${c.id}`}
                className="block rounded-xl border border-[#262626] bg-[#090909] p-5 hover:border-[#3F3F46]"
              >
                <div className="flex items-center justify-between">
                  <span className="text-sm font-medium text-[#F5F5F5]">Recovery #{c.id.slice(0, 8)}</span>
                  <span className="rounded-full border border-[#262626] px-3 py-0.5 text-xs text-[#A1A1AA]">
                    {c.status.replace(/_/g, " ")}
                  </span>
                </div>
                <p className="mt-1 text-xs text-[#71717A]">Campus: {c.campus_id ?? "Unassigned"}</p>
              </Link>
            ))}
          </div>
        )}
      </div>
    );
  }

  if (!activeCase) {
    return (
      <div role="alert" className="mx-auto max-w-3xl p-8 text-sm text-rose-300">
        {error ?? "Recovery case not found."}
      </div>
    );
  }

  return (
    <div className="mx-auto w-full max-w-4xl px-6 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="text-xs uppercase tracking-wider text-[#F5F5F5]">Recovery #{activeCase.id.slice(0, 8)}</span>
          <h1 className="text-2xl font-semibold text-[#F5F5F5]">Handover Coordination</h1>
        </div>
        <span className="rounded-full border border-[#262626] px-3 py-1 text-xs text-[#F5F5F5]">
          Status: {activeCase.status.replace(/_/g, " ")}
        </span>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-950/50 px-4 py-3 text-sm text-rose-300">
          {error}
        </div>
      )}

      {!["completed", "cancelled", "disputed"].includes(activeCase.status) && (
        <form onSubmit={(e) => void handlePropose(e)} className="rounded-xl border border-[#262626] bg-[#090909] p-6 space-y-3">
          <h2 className="text-base font-medium text-[#F5F5F5]">Propose Safe Campus Handover</h2>
          <div className="grid gap-3 sm:grid-cols-2">
            <input
              type="text"
              value={point}
              onChange={(e) => setPoint(e.target.value)}
              placeholder="Campus desk/zone (e.g. Main Library Help Desk)"
              className="rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
            />
            <input
              type="text"
              value={windowText}
              onChange={(e) => setWindowText(e.target.value)}
              placeholder="Time window (e.g. Tomorrow 2:00 PM - 3:00 PM)"
              className="rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
            />
          </div>
          <input
            type="text"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Non-sensitive coordination notes (optional)"
            className="w-full rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
          />
          <button
            type="submit"
            disabled={busy}
            className="rounded-lg bg-[#F5F5F5] px-4 py-2 text-xs font-medium text-[#050505] hover:bg-[#E5E5E5] disabled:opacity-50"
          >
            Propose Arrangement
          </button>
        </form>
      )}

      <section className="rounded-xl border border-[#262626] bg-[#090909] p-6 space-y-3">
        <h2 className="text-base font-medium text-[#F5F5F5]">Proposed Arrangements ({activeCase.arrangements.length})</h2>
        {activeCase.arrangements.map((a) => (
          <div key={a.id} className="rounded-lg border border-[#262626] bg-[#111111] p-3 text-sm space-y-2">
            <div className="flex justify-between">
              <span className="font-medium text-[#F5F5F5]">{a.handover_point} — {a.scheduled_window}</span>
              <span className="text-xs text-[#A1A1AA]">{a.status}</span>
            </div>
            {a.status === "proposed" && user && a.proposed_by !== user.id && (
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void handleRespondArrangement(a.id, "accepted")}
                  className="rounded bg-emerald-600 px-3 py-1 text-xs text-[#F5F5F5] hover:bg-emerald-500 disabled:opacity-50"
                >
                  Accept
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() =>
                    void handleRespondArrangement(
                      a.id,
                      "change_requested",
                      "Please propose another time window."
                    )
                  }
                  className="rounded border border-[#262626] px-3 py-1 text-xs text-[#A1A1AA] hover:text-[#F5F5F5] disabled:opacity-50"
                >
                  Request Change
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void handleRespondArrangement(a.id, "declined", "Declined proposed slot.")}
                  className="rounded border border-[#262626] px-3 py-1 text-xs text-rose-300 hover:bg-rose-950/30 disabled:opacity-50"
                >
                  Decline
                </button>
              </div>
            )}
          </div>
        ))}
      </section>

      {["handover_scheduled", "handover_in_progress"].includes(activeCase.status) && (
        <div className="rounded-xl border border-emerald-500/30 bg-emerald-950/20 p-6 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-base font-medium text-[#F5F5F5]">Confirm Item Handover</h2>
            <p className="text-xs text-[#A1A1AA]">
              Confirmations recorded: {activeCase.confirmations.length}. Both parties (or a coordinator) confirm completion.
            </p>
          </div>
          <button
            type="button"
            disabled={busy || Boolean(user && activeCase.confirmations.some((c) => c.confirmed_by === user.id))}
            onClick={() => void handleConfirmHandover()}
            className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-[#F5F5F5] hover:bg-emerald-500 disabled:opacity-50"
          >
            {user && activeCase.confirmations.some((c) => c.confirmed_by === user.id)
              ? "Handover Confirmed (Awaiting Counterpart)"
              : "Confirm Handover"}
          </button>
        </div>
      )}

      {!["completed", "cancelled", "disputed"].includes(activeCase.status) && (
        <div className="grid gap-4 sm:grid-cols-2">
          <form onSubmit={(e) => void handleDispute(e)} className="rounded-xl border border-[#262626] bg-[#090909] p-5 space-y-3">
            <h2 className="text-sm font-medium text-rose-300">Report a Handover Issue / Dispute</h2>
            <div className="flex gap-2">
              <input
                type="text"
                value={disputeReason}
                onChange={(e) => setDisputeReason(e.target.value)}
                placeholder="Describe the coordination or handover issue..."
                className="flex-1 rounded-lg border border-[#262626] bg-[#111111] px-3 py-1.5 text-sm text-[#F5F5F5]"
              />
              <button
                type="submit"
                disabled={busy}
                className="rounded-lg border border-rose-500/40 px-3 py-1.5 text-xs text-rose-300 hover:bg-rose-950/40"
              >
                Report Issue
              </button>
            </div>
          </form>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!activeCase || cancelReason.trim().length < 5) {
                setError("Enter a brief cancellation reason (at least 5 characters).");
                return;
              }
              setBusy(true);
              setError(null);
              void updateRecoveryStatus(activeCase.id, { status: "cancelled", reason: cancelReason.trim() })
                .then((updated) => {
                  setActiveCase(updated);
                  setCancelReason("");
                })
                .catch((err: unknown) => setError(err instanceof Error ? err.message : "Could not cancel recovery."))
                .finally(() => setBusy(false));
            }}
            className="rounded-xl border border-[#262626] bg-[#090909] p-5 space-y-3"
          >
            <h2 className="text-sm font-medium text-[#A1A1AA]">Cancel Recovery Coordination</h2>
            <div className="flex gap-2">
              <input
                type="text"
                value={cancelReason}
                onChange={(e) => setCancelReason(e.target.value)}
                placeholder="Documented reason for cancellation..."
                className="flex-1 rounded-lg border border-[#262626] bg-[#111111] px-3 py-1.5 text-sm text-[#F5F5F5]"
              />
              <button
                type="submit"
                disabled={busy}
                className="rounded-lg border border-[#262626] px-3 py-1.5 text-xs text-[#A1A1AA] hover:text-[#F5F5F5]"
              >
                Cancel Case
              </button>
            </div>
          </form>
        </div>
      )}

      <section className="rounded-xl border border-[#262626] bg-[#090909] p-6 space-y-2">
        <h2 className="text-base font-medium text-[#F5F5F5]">Recovery Timeline</h2>
        <ul className="space-y-2 text-xs text-[#A1A1AA]">
          {activeCase.events.map((ev) => (
            <li key={ev.id} className="border-l-2 border-[#3F3F46] pl-3 py-0.5">
              <span className="font-medium text-[#F5F5F5]">{ev.event_type.replace(/_/g, " ")}</span>
              {ev.note ? ` — ${ev.note}` : ""} ({new Date(ev.created_at).toLocaleString()})
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
