import React, { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertCircle,
  CheckCircle2,
  Film,
  Loader2,
  UploadCloud,
  X,
} from "lucide-react";
import {
  createRecipeJob,
  requestPresignedUpload,
  uploadFileWithProgress,
} from "../lib/api";
import { formatBytes } from "../lib/format";
import { STOCK_CULINARY_IMAGES } from "../lib/stockImages";
import { PageIntro } from "../components/PageIntro";
import { RecipeVisualFallback } from "../components/RecipeVisualFallback";

const ALLOWED_EXTENSIONS = [".mp4", ".mov", ".webm", ".mkv", ".m4v", ".avi"];
const MAX_SIZE_MB = 150;

export const UploadPage: React.FC = () => {
  const navigate = useNavigate();
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const [titleHint, setTitleHint] = useState("");
  const [languageHint, setLanguageHint] = useState("Hindi / Hinglish");
  const [servingsHint, setServingsHint] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [uploadPercent, setUploadPercent] = useState(0);
  const [phaseLabel, setPhaseLabel] = useState("");

  const validateAndSelect = (selected: File | null) => {
    setError(null);
    if (!selected) return;
    const dot = selected.name.lastIndexOf(".");
    const ext = dot >= 0 ? selected.name.slice(dot).toLowerCase() : "";
    if (!ALLOWED_EXTENSIONS.includes(ext)) {
      setError(
        `Unsupported video type "${ext || "unknown"}". Please upload ${ALLOWED_EXTENSIONS.join(", ")}.`
      );
      return;
    }
    if (selected.size > MAX_SIZE_MB * 1024 * 1024) {
      setError(`File is too large (${formatBytes(selected.size)}). Maximum allowed is ${MAX_SIZE_MB} MB.`);
      return;
    }
    if (selected.size === 0) {
      setError("The selected file appears to be empty.");
      return;
    }
    setFile(selected);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      setError("Please select a cooking video to upload.");
      return;
    }

    setError(null);
    setSubmitting(true);
    setUploadPercent(0);

    try {
      const contentType = file.type || "video/mp4";
      setPhaseLabel("Requesting authorized upload URL...");
      const presigned = await requestPresignedUpload({
        filename: file.name,
        content_type: contentType,
        size_bytes: file.size,
      });

      setPhaseLabel(
        presigned.storage_backend === "s3"
          ? "Uploading video directly to private Amazon S3..."
          : "Uploading video to local development storage..."
      );
      await uploadFileWithProgress({
        uploadUrl: presigned.upload_url,
        file,
        headers: presigned.headers,
        onProgress: setUploadPercent,
      });

      setPhaseLabel("Creating recipe processing job...");
      const parsedServings = servingsHint.trim() ? Number.parseInt(servingsHint, 10) : undefined;
      await createRecipeJob({
        recipe_id: presigned.recipe_id,
        object_key: presigned.object_key,
        original_filename: file.name,
        content_type: contentType,
        size_bytes: file.size,
        title_hint: titleHint.trim() || undefined,
        language_hint: languageHint,
        servings_hint:
          parsedServings && !Number.isNaN(parsedServings) && parsedServings > 0
            ? parsedServings
            : undefined,
      });

      navigate(`/recipes/${presigned.recipe_id}/processing`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed. Please try again.");
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 sm:py-14 animate-fade-in">
      <PageIntro
        eyebrow="AI recipe book generator"
        title="Create a recipe book from a family video."
        description="Upload a cooking video in Hindi, Hinglish, or English. Andaaz Se preserves the cook's exact wording, connects it to real source frames, and keeps AI beginner guidance clearly separate."
      />

      <div className="grid lg:grid-cols-[0.72fr_1.28fr] gap-8 lg:gap-12 mt-10 sm:mt-14 items-start">
        <aside className="lg:sticky lg:top-24 space-y-5">
          <div className="overflow-hidden rounded-[1.75rem] border border-line/80 bg-card shadow-soft">
            <div className="aspect-[5/4] overflow-hidden">
              <RecipeVisualFallback
                title="Your video becomes a visual cookbook"
                caption="Actual frames and timestamps are saved from the uploaded source."
                imageUrl={STOCK_CULINARY_IMAGES[2]}
              />
            </div>
            <div className="p-5 sm:p-6 space-y-4">
              <div>
                <p className="editorial-kicker">A careful process</p>
                <p className="font-display text-xl font-semibold text-ink mt-2">
                  The original evidence stays intact.
                </p>
              </div>
              <div className="space-y-3 text-sm text-ink-muted">
                {[
                  "Real FFmpeg-extracted source frames",
                  "Exact spoken phrases and timestamps",
                  "No invented quantities from vague wording",
                ].map((item) => (
                  <p key={item} className="flex items-start gap-2.5">
                    <CheckCircle2 className="w-4 h-4 text-forest shrink-0 mt-0.5" />
                    {item}
                  </p>
                ))}
              </div>
            </div>
          </div>
        </aside>

        <form onSubmit={handleSubmit} className="quiet-panel p-5 sm:p-8 space-y-6">
        {/* Drop zone */}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragOver(false);
            const dropped = e.dataTransfer.files?.[0] || null;
            validateAndSelect(dropped);
          }}
          onClick={() => !submitting && inputRef.current?.click()}
          className={`rounded-[1.35rem] border border-dashed p-8 sm:p-10 text-center transition-all cursor-pointer ${
            dragOver
              ? "border-forest bg-forest-soft/50"
              : file
              ? "border-forest/50 bg-forest-soft/25"
              : "border-line bg-parchment/35 hover:border-forest/50 hover:bg-parchment/60"
          } ${submitting ? "pointer-events-none opacity-80" : ""}`}
        >
          <input
            ref={inputRef}
            type="file"
            accept="video/*,.mp4,.mov,.webm,.mkv,.m4v,.avi"
            className="hidden"
            onChange={(e) => validateAndSelect(e.target.files?.[0] || null)}
          />

          {!file ? (
            <div className="space-y-3">
              <span className="w-12 h-12 rounded-2xl bg-forest-soft text-forest inline-flex items-center justify-center">
                <UploadCloud className="w-6 h-6" />
              </span>
              <div>
                <p className="font-semibold text-ink">
                  Drag &amp; drop a cooking video here, or click to browse
                </p>
                <p className="text-xs text-ink-muted mt-1">
                  Supported: MP4, MOV, WebM, MKV, M4V, AVI · Max {MAX_SIZE_MB} MB
                </p>
              </div>
            </div>
          ) : (
            <div className="flex items-center justify-between gap-4 text-left bg-card border border-line rounded-xl p-4">
              <div className="flex items-center gap-3 min-w-0">
                <span className="w-10 h-10 rounded-xl bg-terracotta-soft text-terracotta flex items-center justify-center shrink-0">
                  <Film className="w-5 h-5" />
                </span>
                <div className="min-w-0">
                  <p className="font-semibold text-sm text-ink truncate">{file.name}</p>
                  <p className="text-xs text-ink-muted">{formatBytes(file.size)}</p>
                </div>
              </div>
              {!submitting && (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    setFile(null);
                    if (inputRef.current) inputRef.current.value = "";
                  }}
                  className="p-1.5 rounded-lg text-ink-muted hover:text-ink hover:bg-parchment"
                  aria-label="Remove selected file"
                >
                  <X className="w-4 h-4" />
                </button>
              )}
            </div>
          )}
        </div>

        {/* Optional Metadata */}
        <div className="grid sm:grid-cols-2 gap-4">
          <div className="sm:col-span-2">
            <label htmlFor="title-hint" className="block text-sm font-semibold text-ink mb-1.5">
              Recipe name <span className="font-normal text-ink-muted">(optional)</span>
            </label>
            <input
              id="title-hint"
              type="text"
              value={titleHint}
              onChange={(e) => setTitleHint(e.target.value)}
              disabled={submitting}
              placeholder="e.g., Nani's Aloo Methi or Rajma Chawal"
              className="w-full px-3.5 py-2.5 rounded-xl border border-line bg-cream/60 text-sm focus:outline-none focus:ring-2 focus:ring-forest/30 focus:border-forest"
            />
          </div>

          <div>
            <label htmlFor="language-hint" className="block text-sm font-semibold text-ink mb-1.5">
              Spoken language <span className="font-normal text-ink-muted">(optional)</span>
            </label>
            <select
              id="language-hint"
              value={languageHint}
              onChange={(e) => setLanguageHint(e.target.value)}
              disabled={submitting}
              className="w-full px-3.5 py-2.5 rounded-xl border border-line bg-cream/60 text-sm focus:outline-none focus:ring-2 focus:ring-forest/30 focus:border-forest"
            >
              <option value="Hindi / Hinglish">Hindi / Hinglish</option>
              <option value="Hindi">Hindi</option>
              <option value="English">English</option>
              <option value="Marathi">Marathi</option>
              <option value="Gujarati">Gujarati</option>
              <option value="Punjabi">Punjabi</option>
              <option value="Tamil / Tanglish">Tamil / Tanglish</option>
              <option value="Other / No speech">Other / No speech</option>
            </select>
          </div>

          <div>
            <label htmlFor="servings-hint" className="block text-sm font-semibold text-ink mb-1.5">
              Intended servings <span className="font-normal text-ink-muted">(optional)</span>
            </label>
            <input
              id="servings-hint"
              type="number"
              min={1}
              max={50}
              value={servingsHint}
              onChange={(e) => setServingsHint(e.target.value)}
              disabled={submitting}
              placeholder="e.g., 4"
              className="w-full px-3.5 py-2.5 rounded-xl border border-line bg-cream/60 text-sm focus:outline-none focus:ring-2 focus:ring-forest/30 focus:border-forest"
            />
          </div>
        </div>

        {/* Real upload progress */}
        {submitting && (
          <div className="rounded-xl border border-forest/20 bg-forest-soft/50 p-4 space-y-2">
            <div className="flex items-center justify-between text-xs font-semibold text-forest">
              <span className="inline-flex items-center gap-2">
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                {phaseLabel}
              </span>
              <span>{uploadPercent}%</span>
            </div>
            <div className="h-2.5 rounded-full bg-white/80 overflow-hidden">
              <div
                className="h-full bg-forest rounded-full transition-all duration-200"
                style={{ width: `${uploadPercent}%` }}
              />
            </div>
          </div>
        )}

        {error && (
          <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 flex items-start gap-2.5">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pt-2 border-t border-line/70">
          <div className="text-xs text-ink-muted inline-flex items-center gap-1.5">
            <CheckCircle2 className="w-4 h-4 text-forest shrink-0" />
            Private upload · Actual frames saved · No fabricated quantities
          </div>
          <button type="submit" disabled={!file || submitting} className="btn-primary py-3 px-6">
            {submitting ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                Uploading...
              </>
            ) : (
              <>
                <UploadCloud className="w-4 h-4" />
                Upload &amp; Generate Recipe Book
              </>
            )}
          </button>
        </div>
        </form>
      </div>
    </div>
  );
};
