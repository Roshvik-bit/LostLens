import { useState, type ChangeEvent, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { createFoundReport, createLostReport, uploadReportImage } from "../api/client";
import { ITEM_CATEGORIES } from "../constants/categories";

interface PreviewFile {
  file: File;
  url: string;
}

export function ReportFormPage({ mode }: { mode: "lost" | "found" }) {
  const navigate = useNavigate();
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState<string>(ITEM_CATEGORIES[0].value);
  const [color, setColor] = useState("");
  const [brand, setBrand] = useState("");
  const [location, setLocation] = useState("");
  const [dateTime, setDateTime] = useState("");
  const [campusId, setCampusId] = useState("");
  const [previews, setPreviews] = useState<PreviewFile[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const isLost = mode === "lost";

  function handleFileChange(e: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(e.target.files ?? []);
    const next = files.slice(0, 5 - previews.length).map((file) => ({
      file,
      url: URL.createObjectURL(file),
    }));
    setPreviews((prev) => [...prev, ...next]);
    e.target.value = "";
  }

  function removePreview(idx: number) {
    setPreviews((prev) => {
      const target = prev[idx];
      if (target) URL.revokeObjectURL(target.url);
      return prev.filter((_, i) => i !== idx);
    });
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);

    if (title.trim().length < 2) {
      setError("Item title must be at least 2 characters.");
      return;
    }
    if (description.trim().length < 5) {
      setError("Description must be at least 5 characters.");
      return;
    }
    if (color.trim().length < 2) {
      setError("Main color is required.");
      return;
    }
    if (location.trim().length < 2) {
      setError("Approximate location is required.");
      return;
    }
    if (!dateTime) {
      setError(`Approximate date and time ${isLost ? "lost" : "found"} is required.`);
      return;
    }

    setSubmitting(true);
    try {
      const isoDate = new Date(dateTime).toISOString();
      const created = isLost
        ? await createLostReport({
            title: title.trim(),
            description: description.trim(),
            category,
            color: color.trim(),
            brand: brand.trim() || null,
            last_seen_location: location.trim(),
            last_seen_at: isoDate,
            campus_id: campusId.trim() || null,
          })
        : await createFoundReport({
            title: title.trim(),
            description: description.trim(),
            category,
            color: color.trim(),
            brand: brand.trim() || null,
            found_location: location.trim(),
            found_at: isoDate,
            campus_id: campusId.trim() || null,
          });

      for (const p of previews) {
        await uploadReportImage(mode, created.id, p.file);
      }

      navigate(`/reports/${mode}/${created.id}`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to submit report.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto w-full max-w-2xl px-6 py-8">
      <div className="rounded-xl border border-[#262626] bg-[#090909] p-8 shadow-xl">
        <h1 className="text-2xl font-semibold text-[#F5F5F5]">
          {isLost ? "Report Lost Item" : "Report Found Item"}
        </h1>
        <p className="mt-1 text-sm text-[#71717A]">
          {isLost
            ? "Provide non-sensitive details to help identify your lost item."
            : "Use an approximate campus zone or handover desk. Never publish personal contact info."}
        </p>

        {error && (
          <div role="alert" className="mt-4 rounded-lg border border-rose-500/40 bg-rose-950/50 px-4 py-3 text-sm text-rose-300">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-4" noValidate>
          <div>
            <label htmlFor="report-title" className="block text-sm font-medium text-[#A1A1AA]">
              Item title
            </label>
            <input
              id="report-title"
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
              placeholder="e.g. Black North Face Backpack"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="report-category" className="block text-sm font-medium text-[#A1A1AA]">
                Category
              </label>
              <select
                id="report-category"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="mt-1 w-full rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
              >
                {ITEM_CATEGORIES.map((c) => (
                  <option key={c.value} value={c.value}>
                    {c.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="report-color" className="block text-sm font-medium text-[#A1A1AA]">
                Main color
              </label>
              <input
                id="report-color"
                type="text"
                value={color}
                onChange={(e) => setColor(e.target.value)}
                className="mt-1 w-full rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
                placeholder="e.g. Black"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="report-brand" className="block text-sm font-medium text-[#A1A1AA]">
                Brand (optional)
              </label>
              <input
                id="report-brand"
                type="text"
                value={brand}
                onChange={(e) => setBrand(e.target.value)}
                className="mt-1 w-full rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="report-campus" className="block text-sm font-medium text-[#A1A1AA]">
                Campus (optional)
              </label>
              <input
                id="report-campus"
                type="text"
                value={campusId}
                onChange={(e) => setCampusId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
                placeholder="e.g. main-campus"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="report-location" className="block text-sm font-medium text-[#A1A1AA]">
                {isLost ? "Last seen location" : "Approximate found / handover location"}
              </label>
              <input
                id="report-location"
                type="text"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                className="mt-1 w-full rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
                placeholder="e.g. Main Library 2nd Floor"
              />
            </div>

            <div>
              <label htmlFor="report-datetime" className="block text-sm font-medium text-[#A1A1AA]">
                {isLost ? "Approximate date & time lost" : "Approximate date & time found"}
              </label>
              <input
                id="report-datetime"
                type="datetime-local"
                value={dateTime}
                onChange={(e) => setDateTime(e.target.value)}
                className="mt-1 w-full rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label htmlFor="report-description" className="block text-sm font-medium text-[#A1A1AA]">
              Description &amp; visible characteristics
            </label>
            <textarea
              id="report-description"
              rows={4}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#262626] bg-[#111111] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#52525B] focus:outline-none"
              placeholder="Describe visible features, stickers, wear, or approximate size."
            />
          </div>

          <div>
            <label htmlFor="report-images" className="block text-sm font-medium text-[#A1A1AA]">
              Photographs (up to 5, JPEG/PNG/WebP, max 5 MB each)
            </label>
            <input
              id="report-images"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              onChange={handleFileChange}
              className="mt-1 block w-full text-sm text-[#71717A] file:mr-4 file:rounded-lg file:border-0 file:bg-[#161616] file:px-4 file:py-2 file:text-sm file:font-medium file:text-[#F5F5F5] hover:file:bg-[#262626]"
            />
            {previews.length > 0 && (
              <div className="mt-3 grid grid-cols-3 gap-3">
                {previews.map((p, idx) => (
                  <div key={p.url} className="relative rounded-lg border border-[#262626] overflow-hidden">
                    <img src={p.url} alt={`Preview ${idx + 1}`} className="h-24 w-full object-cover" />
                    <button
                      type="button"
                      onClick={() => removePreview(idx)}
                      className="absolute top-1 right-1 rounded bg-[#111111]/80 px-1.5 py-0.5 text-xs text-rose-300 hover:text-rose-200"
                    >
                      Remove
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-[#F5F5F5] px-4 py-2.5 text-sm font-medium text-[#050505] hover:bg-[#E5E5E5] disabled:opacity-50"
          >
            {submitting ? "Submitting report..." : isLost ? "Submit Lost Report" : "Submit Found Report"}
          </button>
        </form>
      </div>
    </div>
  );
}
