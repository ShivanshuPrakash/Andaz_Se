import React from "react";
import { Eye, HelpCircle, MessageSquareQuote, Sparkles } from "lucide-react";
import type { ProvenanceLabel } from "../types";
import { PROVENANCE_META } from "../lib/format";

interface Props {
  provenance: ProvenanceLabel;
  short?: boolean;
  className?: string;
}

const ICONS: Record<ProvenanceLabel, React.FC<{ className?: string }>> = {
  said_by_cook: MessageSquareQuote,
  seen_in_video: Eye,
  ai_suggestion: Sparkles,
  uncertain: HelpCircle,
};

export const ProvenanceBadge: React.FC<Props> = ({ provenance, short = false, className = "" }) => {
  const meta = PROVENANCE_META[provenance] || PROVENANCE_META.uncertain;
  const Icon = ICONS[provenance] || HelpCircle;
  return (
    <span
      title={meta.description}
      className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold tracking-tight whitespace-nowrap ${meta.classes} ${className}`}
    >
      <Icon className="w-3 h-3 shrink-0" />
      {short ? meta.shortLabel : meta.label}
    </span>
  );
};
