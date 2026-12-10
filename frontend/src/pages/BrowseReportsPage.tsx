import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  listFoundReports,
  listLostReports,
  type FoundReportPublic,
  type LostReportPublic,
} from "../api/client";
import { categoryLabel, ITEM_CATEGORIES } from "../constants/categories";

export function BrowseReportsPage({ mode }: { mode: "lost" | "found" }) {
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [items, setItems] = useState<(LostReportPublic | FoundReportPublic)[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const pageSize = 12;

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    const params = { q, category, status, page, page_size: pageSize };
    const req = mode === "lost" ? listLostReports(params) : listFoundReports(params);
    req
      .then((res) => {
        if (active) {
          setItems(res.items);
          setTotal(res.total);
        }
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load reports.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [mode, q, category, status, page]);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div className="mx-auto w-full max-w-5xl px-6 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-semibold text-[#F5F5F5]">
          {mode === "lost" ? "Lost Items" : "Found Items"}
        </h1>
        <Link
          to={mode === "lost" ? "/report-lost" : "/report-found"}
          className="rounded-lg bg-[#F5F5F5] px-4 py-2 text-sm font-medium text-[#050505] hover:bg-[#E5E5E5]"
        >
          {mode === "lost" ? "Report Lost Item" : "Report Found Item"}
        </Link>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <input
          type="search"
          aria-label="Search reports"
          value={q}
          onChange={(e) => {
            setPage(1);
            setQ(e.target.value);
          }}
          placeholder="Search title or description..."
          className="rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
        />

        <select
          aria-label="Filter by category"
          value={category}
          onChange={(e) => {
            setPage(1);
            setCategory(e.target.value);
          }}
          className="rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
        >
          <option value="">All categories</option>
          {ITEM_CATEGORIES.map((c) => (
            <option key={c.value} value={c.value}>
              {c.label}
            </option>
          ))}
        </select>

        <select
          aria-label="Filter by status"
          value={status}
          onChange={(e) => {
            setPage(1);
            setStatus(e.target.value);
          }}
          className="rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
        >
          <option value="">All statuses</option>
          {mode === "lost" ? (
            <>
              <option value="open">Open</option>
              <option value="resolved">Resolved</option>
              <option value="closed">Closed</option>
            </>
          ) : (
            <>
              <option value="available">Available</option>
              <option value="handed_over">Handed Over</option>
              <option value="closed">Closed</option>
            </>
          )}
        </select>
      </div>

      {loading && <p className="text-sm text-[#71717A]">Loading reports...</p>}
      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-950/50 px-4 py-3 text-sm text-rose-300">
          {error}
        </div>
      )}

      {!loading && !error && items.length === 0 && (
        <div className="rounded-xl border border-[#262626] bg-[#0B0B0B] p-8 text-center text-sm text-[#71717A]">
          No {mode} reports match your current filters.
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {items.map((item) => {
          const loc = "last_seen_location" in item ? item.last_seen_location : item.found_location;
          return (
            <Link
              key={item.id}
              to={`/reports/${mode}/${item.id}`}
              className="rounded-xl border border-[#262626] bg-[#090909] p-5 hover:border-[#3F3F46] transition flex flex-col justify-between gap-3"
            >
              <div>
                <div className="flex items-center justify-between gap-2 text-xs">
                  <span className="text-[#F5F5F5]">{categoryLabel(item.category)}</span>
                  <span className="rounded-full border border-[#262626] px-2 py-0.5 text-[#A1A1AA]">
                    {item.status}
                  </span>
                </div>
                <h2 className="mt-2 text-base font-medium text-[#F5F5F5]">{item.title}</h2>
                <p className="mt-1 text-xs text-[#71717A] line-clamp-2">{item.description}</p>
              </div>
              <div className="text-xs text-[#71717A]">
                <span>{loc}</span>
              </div>
            </Link>
          );
        })}
      </div>

      {totalPages > 1 && (
        <div className="flex items-center justify-between pt-2 text-sm text-[#71717A]">
          <span>
            Page {page} of {totalPages} ({total} total)
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
              className="rounded border border-[#262626] px-3 py-1 disabled:opacity-40"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
              className="rounded border border-[#262626] px-3 py-1 disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
