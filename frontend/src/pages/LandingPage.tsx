import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  BookOpen,
  Camera,
  Check,
  ChefHat,
  Mic2,
  Sparkles,
  UploadCloud,
} from "lucide-react";
import { fetchHealth } from "../lib/api";
import { STOCK_CULINARY_IMAGES } from "../lib/stockImages";
import type { HealthResponse } from "../types";

export const LandingPage: React.FC = () => {
  const [health, setHealth] = useState<HealthResponse | null>(null);

  useEffect(() => {
    fetchHealth().then(setHealth).catch(() => setHealth(null));
  }, []);

  return (
    <div className="landing-shell animate-fade-in">
      <section className="landing-hero">
        <div className="landing-hero-image" aria-hidden="true" />
        <div className="landing-hero-shade" aria-hidden="true" />

        <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 min-h-[36rem] sm:min-h-[42rem] lg:min-h-[45rem] flex items-center py-14">
          <div className="max-w-3xl text-white">
            <div className="landing-kicker">
              <Sparkles className="w-4 h-4" />
              A kitchen companion for family recipes
            </div>

            <h1 className="landing-title">
              Recipes that
              <span className="block">remember the hand</span>
              <span className="block text-[#e7ad58]">behind them.</span>
            </h1>

            <p className="landing-lead">
              Turn a home-cooking video into a visual recipe book, then cook with an AI
              companion that reads each step and checks your pan when you ask.
            </p>

            <div className="flex flex-col sm:flex-row gap-3 mt-8">
              <Link
                to="/upload"
                className="landing-primary-action"
              >
                <UploadCloud className="w-5 h-5" />
                Create my recipe book
              </Link>
              <Link
                to="/recipes/sample-dadi-dal-tadka/cook"
                className="landing-secondary-action"
              >
                <Mic2 className="w-5 h-5" />
                Try guided cooking
              </Link>
            </div>

            <div className="flex flex-wrap gap-x-6 gap-y-2 mt-8 text-xs text-white/65">
              {["Real source timestamps", "No invented quantities", "Camera checks on demand"].map(
                (item) => (
                  <span key={item} className="inline-flex items-center gap-2">
                    <Check className="w-4 h-4 text-[#e7ad58]" />
                    {item}
                  </span>
                )
              )}
            </div>
          </div>

          <div className="landing-floating-note hidden lg:block">
            <div className="flex items-center gap-3">
              <span className="w-10 h-10 rounded-full bg-[#e7ad58] text-[#241c16] flex items-center justify-center">
                <Mic2 className="w-5 h-5" />
              </span>
              <div>
                <p className="text-[0.65rem] font-bold uppercase tracking-[0.18em] text-[#e7ad58]">
                  AI voice
                </p>
                <p className="font-display text-lg text-white mt-0.5">
                  “I’ll guide you step by step.”
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="landing-intro">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 sm:py-20">
          <div className="grid lg:grid-cols-[0.78fr_1.22fr] gap-10 lg:gap-16 items-start">
            <div>
              <p className="landing-section-kicker">Built for real kitchens</p>
              <h2 className="landing-section-title">
                Less guessing.
                <span className="block text-[#b85d3b]">More confidence.</span>
              </h2>
            </div>
            <div className="grid sm:grid-cols-2 gap-4">
              {[
                {
                  icon: UploadCloud,
                  title: "Upload the video",
                  text: "A private, direct upload preserves the original family cooking video.",
                },
                {
                  icon: BookOpen,
                  title: "Read the evidence",
                  text: "Original wording, timestamps, frames, and uncertainties stay distinct.",
                },
                {
                  icon: Camera,
                  title: "Check the pan",
                  text: "Send a single camera snapshot only when you want a visual check.",
                },
                {
                  icon: Mic2,
                  title: "Cook by voice",
                  text: "Hear each step clearly while keeping your hands focused on cooking.",
                },
              ].map((item, index) => (
                <article
                  key={item.title}
                  className={`landing-feature-card ${index === 0 ? "landing-feature-card-accent" : ""}`}
                >
                  <span className="landing-feature-icon">
                    <item.icon className="w-5 h-5" />
                  </span>
                  <h3>{item.title}</h3>
                  <p>{item.text}</p>
                </article>
              ))}
            </div>
          </div>
        </div>
      </section>

      <section className="landing-story">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 sm:py-20">
          <div className="grid lg:grid-cols-12 gap-8 items-stretch">
            <div className="lg:col-span-7 landing-story-image">
              <img
                src={STOCK_CULINARY_IMAGES[1]}
                alt="Indian cooking preparation"
                className="w-full h-full object-cover"
              />
              <div className="landing-image-label">
                <ChefHat className="w-4 h-4" />
                Stock kitchen image
              </div>
            </div>

            <div className="lg:col-span-5 landing-story-copy">
              <p className="landing-section-kicker">The original voice stays visible</p>
              <h2 className="font-display text-3xl sm:text-4xl font-semibold text-[#241c16] leading-tight mt-3">
                “Thoda sa tel daal do.”
              </h2>
              <p className="text-sm sm:text-base text-[#675d55] leading-relaxed mt-4">
                Andaaz Se keeps the cook’s exact wording and timing. If the video does not support
                a precise quantity, it says so instead of guessing.
              </p>

              <div className="mt-8 space-y-3">
                {[
                  "Spoken phrase and audio timestamp",
                  "Matched source frame when confirmed",
                  "AI guidance clearly marked as suggestion",
                ].map((item) => (
                  <div key={item} className="flex items-start gap-3 text-sm text-[#342a23]">
                    <span className="mt-0.5 w-5 h-5 rounded-full bg-[#e7ad58]/25 text-[#9d552f] flex items-center justify-center shrink-0">
                      <Check className="w-3.5 h-3.5" />
                    </span>
                    {item}
                  </div>
                ))}
              </div>

              <Link to="/recipes" className="landing-text-link">
                Explore the recipe library
                <ArrowRight className="w-4 h-4" />
              </Link>
            </div>
          </div>
        </div>
      </section>

      <section className="landing-close">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 sm:py-20">
          <div className="landing-close-panel">
            <div>
              <p className="landing-section-kicker text-[#e7ad58]">Your family’s kitchen, preserved</p>
              <h2 className="font-display text-3xl sm:text-4xl font-semibold text-white leading-tight mt-3">
                Start with one cooking video.
              </h2>
              <p className="text-sm text-white/65 max-w-xl mt-3">
                Create a visual recipe book first, then move into the immersive cooking companion.
              </p>
            </div>
            <Link to="/upload" className="landing-primary-action shrink-0">
              <UploadCloud className="w-5 h-5" />
              Upload a video
            </Link>
          </div>

          {health && (
            <div className="flex flex-wrap justify-center gap-2 mt-8 text-[0.68rem] uppercase tracking-[0.12em] text-white/45">
              <span>Storage: {health.storage_backend}</span>
              <span>•</span>
              <span>FFmpeg: {health.ffmpeg_available ? "ready" : "unavailable"}</span>
              <span>•</span>
              <span>Gemini: {health.gemini_configured ? "configured" : "key required"}</span>
            </div>
          )}
        </div>
      </section>
    </div>
  );
};
