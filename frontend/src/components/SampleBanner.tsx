import React from "react";
import { Link } from "react-router-dom";
import { Info, UploadCloud } from "lucide-react";

export const SampleBanner: React.FC = () => (
  <div className="rounded-xl border border-turmeric/40 bg-turmeric-soft px-4 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-sm">
    <div className="flex items-start gap-2.5 text-[#6D4B0B]">
      <Info className="w-4 h-4 shrink-0 mt-0.5" />
      <p>
        <strong className="font-semibold">Sample Data:</strong> This recipe is included for
        exploration only — no video frames or Gemini output were fabricated. Upload a real cooking
        video to generate an evidence-backed recipe book with extracted frames.
      </p>
    </div>
    <Link to="/upload" className="btn-primary py-1.5 px-3.5 text-xs shrink-0">
      <UploadCloud className="w-3.5 h-3.5" />
      Upload Real Video
    </Link>
  </div>
);
