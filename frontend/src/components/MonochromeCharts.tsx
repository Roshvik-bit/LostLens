export interface CategoryMetric {
  label: string;
  lost: number;
  found: number;
}

export interface DonutSegment {
  label: string;
  value: number;
}

const DONUT_SHADES = ["#F5F5F5", "#A1A1AA", "#71717A", "#52525B", "#3F3F46", "#27272A"];

export function MonochromeRadarChart({ data }: { data: CategoryMetric[] }) {
  const totalCount = data.reduce((acc, d) => acc + d.lost + d.found, 0);
  if (data.length < 3 || totalCount === 0) {
    return (
      <div className="flex h-56 items-center justify-center rounded-xl border border-[#1D1D1D] bg-[#0B0B0B] px-4 text-center text-xs text-[#71717A]">
        Submit lost or found reports across categories to populate category analytics.
      </div>
    );
  }

  const size = 240;
  const cx = size / 2;
  const cy = size / 2;
  const radius = 78;
  const maxVal = Math.max(1, ...data.flatMap((d) => [d.lost, d.found]));
  const n = data.length;

  const angleFor = (idx: number) => (Math.PI * 2 * idx) / n - Math.PI / 2;
  const pointAt = (idx: number, val: number) => {
    const r = (val / maxVal) * radius;
    const a = angleFor(idx);
    return `${(cx + r * Math.cos(a)).toFixed(1)},${(cy + r * Math.sin(a)).toFixed(1)}`;
  };

  const rings = [0.33, 0.66, 1.0];
  const lostPoly = data.map((d, i) => pointAt(i, d.lost)).join(" ");
  const foundPoly = data.map((d, i) => pointAt(i, d.found)).join(" ");

  return (
    <div className="flex flex-col items-center">
      <svg viewBox={`0 0 ${size} ${size}`} className="w-full max-w-[240px]" role="img" aria-label="Category analytics radar chart">
        <title>Category analytics radar chart comparing lost and found reports</title>
        {rings.map((ring) => {
          const pts = data
            .map((_, i) => {
              const r = radius * ring;
              const a = angleFor(i);
              return `${(cx + r * Math.cos(a)).toFixed(1)},${(cy + r * Math.sin(a)).toFixed(1)}`;
            })
            .join(" ");
          return <polygon key={ring} points={pts} fill="none" stroke="#222222" strokeWidth="1" />;
        })}

        {data.map((d, i) => {
          const a = angleFor(i);
          const x2 = cx + radius * Math.cos(a);
          const y2 = cy + radius * Math.sin(a);
          const lx = cx + (radius + 20) * Math.cos(a);
          const ly = cy + (radius + 16) * Math.sin(a);
          return (
            <g key={d.label}>
              <line x1={cx} y1={cy} x2={x2} y2={y2} stroke="#1D1D1D" strokeWidth="1" />
              <text
                x={lx}
                y={ly}
                textAnchor="middle"
                dominantBaseline="middle"
                className="fill-[#71717A] text-[9px]"
              >
                {d.label.slice(0, 10)}
              </text>
            </g>
          );
        })}

        <polygon points={foundPoly} fill="#A1A1AA" fillOpacity="0.16" stroke="#A1A1AA" strokeWidth="1.5" strokeDasharray="3 2" />
        <polygon points={lostPoly} fill="#F5F5F5" fillOpacity="0.20" stroke="#F5F5F5" strokeWidth="1.75" />
      </svg>

      <div className="mt-2 flex items-center gap-4 text-[11px] text-[#A1A1AA]">
        <span className="flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-sm bg-[#F5F5F5]" /> Lost
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-sm bg-[#71717A] ring-1 ring-[#A1A1AA]" /> Found
        </span>
      </div>
    </div>
  );
}

export function MonochromeDonutChart({
  title,
  segments,
  emptyLabel = "No data yet",
}: {
  title: string;
  segments: DonutSegment[];
  emptyLabel?: string;
}) {
  const nonZero = segments.filter((s) => s.value > 0);
  const total = nonZero.reduce((acc, s) => acc + s.value, 0);

  if (total === 0) {
    return (
      <div className="rounded-xl border border-[#1D1D1D] bg-[#0B0B0B] p-4">
        <p className="text-xs font-medium text-[#A1A1AA]">{title}</p>
        <div className="mt-3 flex h-28 items-center justify-center text-xs text-[#71717A]">
          {emptyLabel}
        </div>
      </div>
    );
  }

  const size = 128;
  const strokeWidth = 14;
  const r = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * r;
  let offset = 0;

  return (
    <div className="rounded-xl border border-[#1D1D1D] bg-[#0B0B0B] p-4 space-y-3">
      <p className="text-xs font-medium text-[#A1A1AA]">{title}</p>
      <div className="flex items-center gap-4">
        <div className="relative h-28 w-28 shrink-0">
          <svg viewBox={`0 0 ${size} ${size}`} className="h-full w-full -rotate-90" role="img" aria-label={title}>
            <title>{title}</title>
            <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#1A1A1A" strokeWidth={strokeWidth} />
            {nonZero.map((seg, idx) => {
              const dash = (seg.value / total) * circumference;
              const currentOffset = offset;
              offset += dash;
              return (
                <circle
                  key={seg.label}
                  cx={size / 2}
                  cy={size / 2}
                  r={r}
                  fill="none"
                  stroke={DONUT_SHADES[idx % DONUT_SHADES.length]}
                  strokeWidth={strokeWidth}
                  strokeDasharray={`${Math.max(0, dash - 1.5)} ${circumference}`}
                  strokeDashoffset={-currentOffset}
                />
              );
            })}
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <span className="text-lg font-semibold tabular-nums text-[#F5F5F5]">{total}</span>
            <span className="text-[10px] text-[#71717A]">total</span>
          </div>
        </div>

        <ul className="min-w-0 flex-1 space-y-1.5 text-xs">
          {nonZero.slice(0, 5).map((seg, idx) => (
            <li key={seg.label} className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-2 truncate text-[#A1A1AA]">
                <span
                  className="h-2 w-2 shrink-0 rounded-sm"
                  style={{ backgroundColor: DONUT_SHADES[idx % DONUT_SHADES.length] }}
                />
                <span className="truncate capitalize">{seg.label.replace(/_/g, " ")}</span>
              </span>
              <span className="tabular-nums text-[#F5F5F5]">{seg.value}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
