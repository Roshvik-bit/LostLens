import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  listFoundReports,
  listLostReports,
  type FoundReportPublic,
  type LostReportPublic,
} from "../api/client";

export function MyReportsPage() {
  const [lost, setLost] = useState<LostReportPublic[]>([]);
  const [found, setFound] = useState<FoundReportPublic[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    Promise.all([
      listLostReports({ mine: true, page_size: 20 }),
      listFoundReports({ mine: true, page_size: 20 }),
    ])
      .then(([l, f]) => {
        if (active) {
          setLost(l.items);
          setFound(f.items);
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return <div className="p-8 text-sm text-[#71717A]">Loading your reports...</div>;
  }

  return (
    <div className="mx-auto w-full max-w-4xl px-6 py-8 space-y-8">
      <h1 className="text-2xl font-semibold text-[#F5F5F5]">My Reports</h1>

      <section className="space-y-3">
        <h2 className="text-lg font-medium text-[#F5F5F5]">Lost Reports ({lost.length})</h2>
        {lost.length === 0 ? (
          <p className="text-sm text-[#71717A]">You have not submitted any lost-item reports.</p>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2">
            {lost.map((r) => (
              <Link
                key={r.id}
                to={`/reports/lost/${r.id}`}
                className="rounded-lg border border-[#262626] bg-[#090909] p-4 hover:border-[#3F3F46]"
              >
                <div className="flex justify-between text-xs text-[#71717A]">
                  <span>{r.last_seen_location}</span>
                  <span>{r.status}</span>
                </div>
                <p className="mt-1 font-medium text-[#F5F5F5]">{r.title}</p>
              </Link>
            ))}
          </div>
        )}
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-medium text-[#F5F5F5]">Found Reports ({found.length})</h2>
        {found.length === 0 ? (
          <p className="text-sm text-[#71717A]">You have not submitted any found-item reports.</p>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2">
            {found.map((r) => (
              <Link
                key={r.id}
                to={`/reports/found/${r.id}`}
                className="rounded-lg border border-[#262626] bg-[#090909] p-4 hover:border-[#3F3F46]"
              >
                <div className="flex justify-between text-xs text-[#71717A]">
                  <span>{r.found_location}</span>
                  <span>{r.status}</span>
                </div>
                <p className="mt-1 font-medium text-[#F5F5F5]">{r.title}</p>
              </Link>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
