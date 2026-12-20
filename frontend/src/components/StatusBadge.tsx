import React from "react";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";
import type { ProcessingStatus } from "../types";
import { STATUS_META } from "../lib/format";

interface Props {
  status: ProcessingStatus;
  className?: string;
}

export const StatusBadge: React.FC<Props> = ({ status, className = "" }) => {
  const meta = STATUS_META[status] || STATUS_META.queued;
  const isBusy =
    status === "uploading" ||
    status === "queued" ||
    status === "processing_video" ||
    status === "extracting_steps" ||
    status === "generating_recipe";

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border whitespace-nowrap ${meta.classes} ${className}`}
    >
      {status === "ready" && <CheckCircle2 className="w-3.5 h-3.5" />}
      {status === "failed" && <AlertCircle className="w-3.5 h-3.5" />}
      {isBusy && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
      {meta.label}
    </span>
  );
};
