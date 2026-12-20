import React, { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Loader2,
  RefreshCw,
} from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { PageIntro } from "../components/PageIntro";
import { fetchRecipeStatus, retryRecipe } from "../lib/api";
import type { ProcessingStatus, StatusResponse } from "../types";

const STAGE_ORDER: { key: ProcessingStatus; label: string; desc: string }[] = [
  { key: "queued", label: "Video uploaded & queued", desc: "Stored securely and job recorded." },
  {
    key: "processing_video",
    label: "Processing video with FFmpeg",
    desc: "Inspecting duration, extracting representative frames and audio.",
  },
  {
    key: "extracting_steps",
    label: "Pass 1: Extracting cooking evidence",
    desc: "Identifying spoken wording, visual cues, timestamps, and uncertainties.",
  },
  {
    key: "generating_recipe",
    label: "Pass 2: Writing beginner guidance",
    desc: "Adding explanations, common mistakes, and recovery tips separately.",
  },
  { key: "ready", label: "Recipe book ready", desc: "Open your visual recipe book." },
];

function stageIndex(status: ProcessingStatus): number {
  if (status === "uploading") return 0;
  const idx = STAGE_ORDER.findIndex((s) => s.key === status);
  return idx >= 0 ? idx : 0;
}

export const ProcessingPage: React.FC = () => {
  const { recipeId } = useParams<{ recipeId: string }>();
  const navigate = useNavigate();
  const [statusData, setStatusData] = useState<StatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [retrying, setRetrying] = useState(false);

  useEffect(() => {
    if (!recipeId) return;
    let active = true;
    let timer: number | undefined;

    const poll = async () => {
      try {
        const res = await fetchRecipeStatus(recipeId);
        if (!active) return;
        setStatusData(res);
        setError(null);
        if (res.processing_status === "ready") {
          timer = window.setTimeout(() => {
            if (active) navigate(`/recipes/${recipeId}`);
          }, 900);
          return;
        }
        if (res.processing_status !== "failed") {
          timer = window.setTimeout(poll, 2200);
        }
      } catch (err) {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Could not check processing status.");
        timer = window.setTimeout(poll, 4000);
      }
    };

    poll();
    return () => {
      active = false;
      if (timer) window.clearTimeout(timer);
    };
  }, [recipeId, navigate]);

  const handleRetry = async () => {
    if (!recipeId) return;
    setRetrying(true);
    setError(null);
    try {
      const updated = await retryRecipe(recipeId);
      setStatusData(updated);
      // Force reload polling cycle by toggling navigate/refresh
      window.location.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Retry failed.");
      setRetrying(false);
    }
  };

  const currentIdx = statusData ? stageIndex(statusData.processing_status) : 0;
  const isFailed = statusData?.processing_status === "failed";
  const isReady = statusData?.processing_status === "ready";

  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-10 sm:py-14 animate-fade-in">
      <PageIntro
        eyebrow="Video processing pipeline"
        title={
          isFailed
            ? "Processing paused."
            : isReady
            ? "Your recipe book is ready."
            : "Building your recipe book."
        }
        description="Your video is being inspected, evidence is extracted, and beginner guidance is added in a separate pass."
        actions={statusData ? <StatusBadge status={statusData.processing_status} /> : undefined}
      />

      <div className="quiet-panel p-5 sm:p-8 space-y-7 mt-10">

        {/* Progress Bar */}
        <div className="space-y-2">
          <div className="flex items-center justify-between text-xs font-semibold text-ink-muted">
            <span>{statusData?.processing_stage_message || "Checking job status..."}</span>
            <span>{statusData?.processing_progress ?? 5}%</span>
          </div>
          <div className="h-3 rounded-full bg-parchment overflow-hidden">
            <div
              className={`h-full rounded-full transition-all duration-500 ${
                isFailed ? "bg-red-500" : isReady ? "bg-forest" : "bg-terracotta"
              }`}
              style={{ width: `${Math.max(5, statusData?.processing_progress ?? 5)}%` }}
            />
          </div>
        </div>

        {/* Stage Checklist */}
        <ol className="space-y-3 pt-2">
          {STAGE_ORDER.map((stage, idx) => {
            const done = isReady || (!isFailed && idx < currentIdx);
            const active = !isFailed && !isReady && idx === currentIdx;

            return (
              <li
                key={stage.key}
                className={`rounded-xl border p-3.5 flex items-start gap-3 transition-colors ${
                  done
                    ? "bg-forest-soft/50 border-forest/20"
                    : active
                    ? "bg-terracotta-soft/50 border-terracotta/30"
                    : "bg-cream/50 border-line"
                }`}
              >
                <div className="mt-0.5 shrink-0">
                  {done ? (
                    <CheckCircle2 className="w-5 h-5 text-forest" />
                  ) : active ? (
                    <Loader2 className="w-5 h-5 text-terracotta animate-spin" />
                  ) : (
                    <span className="w-5 h-5 rounded-full border-2 border-line block" />
                  )}
                </div>
                <div>
                  <p className={`text-sm font-semibold ${done || active ? "text-ink" : "text-ink-muted"}`}>
                    {stage.label}
                  </p>
                  <p className="text-xs text-ink-muted mt-0.5">{stage.desc}</p>
                </div>
              </li>
            );
          })}
        </ol>

        {(isFailed || error) && (
          <div className="rounded-xl border border-red-200 bg-red-50 p-4 space-y-2 text-sm text-red-700">
            <div className="flex items-start gap-2">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <div>
                <p className="font-semibold">Error details</p>
                <p className="text-xs mt-1 leading-relaxed break-words">
                  {statusData?.error_message || error}
                </p>
              </div>
            </div>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3 pt-4 border-t border-line/70">
          <Link to="/recipes" className="btn-secondary">
            Back to Library
          </Link>
          <div className="flex items-center gap-2.5">
            {isFailed && statusData?.can_retry && (
              <button
                type="button"
                onClick={handleRetry}
                disabled={retrying}
                className="btn-accent"
              >
                {retrying ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <RefreshCw className="w-4 h-4" />
                )}
                Retry Processing
              </button>
            )}
            {isReady && recipeId && (
              <Link to={`/recipes/${recipeId}`} className="btn-primary">
                Open Recipe Book
                <ArrowRight className="w-4 h-4" />
              </Link>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
