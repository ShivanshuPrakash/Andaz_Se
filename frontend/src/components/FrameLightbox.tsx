import React, { useEffect } from "react";
import { Clock, X } from "lucide-react";
import { formatTimestamp } from "../lib/format";

interface Props {
  imageUrl: string;
  caption: string;
  timestampSec?: number | null;
  onClose: () => void;
}

export const FrameLightbox: React.FC<Props> = ({ imageUrl, caption, timestampSec, onClose }) => {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div
      className="fixed inset-0 z-50 bg-ink/80 backdrop-blur-sm flex items-center justify-center p-4"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
    >
      <div
        className="max-w-3xl w-full bg-card rounded-2xl overflow-hidden shadow-2xl border border-line"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="relative bg-black">
          <img src={imageUrl} alt={caption} className="w-full max-h-[70vh] object-contain mx-auto" />
          <button
            type="button"
            onClick={onClose}
            className="absolute top-3 right-3 w-9 h-9 rounded-full bg-ink/75 text-white flex items-center justify-center hover:bg-ink"
            aria-label="Close frame preview"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="px-5 py-3.5 flex items-center justify-between gap-4">
          <p className="text-sm font-medium text-ink">{caption}</p>
          {timestampSec !== null && timestampSec !== undefined && (
            <span className="inline-flex items-center gap-1 text-xs font-semibold text-forest bg-forest-soft px-2.5 py-1 rounded-full shrink-0">
              <Clock className="w-3.5 h-3.5" />
              Source {formatTimestamp(timestampSec)}
            </span>
          )}
        </div>
      </div>
    </div>
  );
};
