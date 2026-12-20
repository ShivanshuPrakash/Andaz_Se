import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Camera,
  CameraOff,
  CheckCircle2,
  Eye,
  HelpCircle,
  Loader2,
  Mic2,
  Minus,
  Plus,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Upload,
  Users,
  Volume2,
  VolumeX,
} from "lucide-react";
import { ProvenanceBadge } from "../components/ProvenanceBadge";
import { SampleBanner } from "../components/SampleBanner";
import {
  checkCookingFrame,
  fetchRecipe,
  submitCookingFeedback,
  synthesizeCookingSpeech,
} from "../lib/api";
import { COOKING_STATE_META, formatTimestamp } from "../lib/format";
import { formatQuantity, scaleIngredients } from "../lib/scaling";
import { COOKING_KITCHEN_IMAGE } from "../lib/stockImages";
import type {
  CookingCheckResponse,
  CookingFeedbackResponse,
  CookingState,
  Ingredient,
  IngredientAction,
  Recipe,
} from "../types";

function getIngredientActionItems(
  ingredients: Ingredient[]
): Array<{ ingredient: Ingredient; action: IngredientAction }> {
  return ingredients.flatMap((ingredient) => {
    if (ingredient.actions?.length) {
      return ingredient.actions.map((action) => ({ ingredient, action }));
    }
    if (!ingredient.action_frame_url) return [];
    return [
      {
        ingredient,
        action: {
          step_number: ingredient.step_number || 0,
          original_spoken_description: ingredient.original_spoken_description,
          audio_timestamp_sec: ingredient.audio_timestamp_sec,
          visual_timestamp_sec: ingredient.visual_timestamp_sec,
          action_frame_key: ingredient.action_frame_key,
          action_frame_url: ingredient.action_frame_url,
          action_frame_timestamp_sec: ingredient.action_frame_timestamp_sec,
          visual_observation: ingredient.visual_observation,
          visual_quantity_assessment: ingredient.visual_quantity_assessment,
          visual_quantity_estimate: ingredient.visual_quantity_estimate,
          visual_quantity_range_min: ingredient.visual_quantity_range_min,
          visual_quantity_range_max: ingredient.visual_quantity_range_max,
          visual_quantity_unit: ingredient.visual_quantity_unit,
          visual_quantity_confidence: ingredient.visual_quantity_confidence,
          visual_quantity_uncertainty: ingredient.visual_quantity_uncertainty,
        },
      },
    ];
  });
}

const QUICK_ISSUES = [
  { key: "onions_browning_fast", label: "Onions browning fast" },
  { key: "gravy_too_thick", label: "Gravy too thick" },
  { key: "food_sticking", label: "Food sticking" },
  { key: "excess_liquid", label: "Too much liquid" },
  { key: "spices_burning", label: "Spices burning" },
];

export const CookingAssistantPage: React.FC = () => {
  const { recipeId } = useParams<{ recipeId: string }>();
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audioUrlRef = useRef<string | null>(null);

  const [recipe, setRecipe] = useState<Recipe | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [stepIdx, setStepIdx] = useState(0);
  const [servings, setServings] = useState(4);
  const [showIngredients, setShowIngredients] = useState(false);

  // Deterministic state machine per active session
  const [cookingState, setCookingState] = useState<CookingState>("not_started");
  const [readyCount, setReadyCount] = useState(0);
  const [observationsHistory, setObservationsHistory] = useState<string[]>([]);

  // Camera state
  const [cameraActive, setCameraActive] = useState(false);
  const [cameraReady, setCameraReady] = useState(false);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const [periodicEnabled, setPeriodicEnabled] = useState(true);
  const [checking, setChecking] = useState(false);
  const [checkError, setCheckError] = useState<string | null>(null);
  const [lastCheck, setLastCheck] = useState<CookingCheckResponse | null>(null);
  const [lastSnapshotUrl, setLastSnapshotUrl] = useState<string | null>(null);

  // Manual recovery feedback
  const [feedbackOpen, setFeedbackOpen] = useState(false);
  const [feedbackText, setFeedbackText] = useState("");
  const [feedbackLoading, setFeedbackLoading] = useState(false);
  const [feedbackResult, setFeedbackResult] = useState<CookingFeedbackResponse | null>(null);
  const [feedbackError, setFeedbackError] = useState<string | null>(null);
  const [voiceEnabled, setVoiceEnabled] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [voiceLanguage, setVoiceLanguage] = useState<"en-IN" | "hi-IN">("en-IN");
  const [voiceError, setVoiceError] = useState<string | null>(null);

  useEffect(() => {
    if (!recipeId) return;
    setLoading(true);
    fetchRecipe(recipeId)
      .then((data) => {
        setRecipe(data);
        setServings(data.original_servings || 4);
      })
      .catch((err) => setLoadError(err instanceof Error ? err.message : "Could not load recipe."))
      .finally(() => setLoading(false));
  }, [recipeId]);

  const stopCamera = useCallback(() => {
    setPeriodicEnabled(false);
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setCameraActive(false);
    setCameraReady(false);
  }, []);

  useEffect(() => {
    return () => stopCamera();
  }, [stopCamera]);

  useEffect(() => {
    return () => {
      audioRef.current?.pause();
      if (audioUrlRef.current) URL.revokeObjectURL(audioUrlRef.current);
    };
  }, []);

  useEffect(() => {
    if (!cameraActive || !streamRef.current || !videoRef.current) return;
    const video = videoRef.current;
    const stream = streamRef.current;
    video.srcObject = stream;

    const startPreview = async () => {
      try {
        await video.play();
        setCameraReady(true);
      } catch {
        setCameraError(
          "The camera stream is available, but the preview could not start. Tap the camera preview or reload the page."
        );
      }
    };

    video.addEventListener("loadedmetadata", startPreview);
    if (video.readyState >= HTMLMediaElement.HAVE_METADATA) {
      void startPreview();
    }
    return () => video.removeEventListener("loadedmetadata", startPreview);
  }, [cameraActive]);

  const enableCamera = async () => {
    setCameraError(null);
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setCameraError(
        "Camera access is not supported in this browser or context (requires HTTPS or localhost). You can still upload a photo snapshot below."
      );
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "environment" }, width: { ideal: 960 } },
        audio: false,
      });
      streamRef.current = stream;
      setCameraReady(false);
      setCameraActive(true);
      if (cookingState === "not_started") setCookingState("in_progress");
    } catch (err) {
      const msg =
        err instanceof DOMException && err.name === "NotAllowedError"
          ? "Camera permission was denied. Allow camera access in your browser settings, or upload a photo snapshot instead."
          : "Could not start the camera. Make sure no other app is using it, or upload a photo snapshot instead.";
      setCameraError(msg);
      setCameraActive(false);
    }
  };

  const currentStep = recipe?.steps[stepIdx];
  const currentStepIngredientActions = useMemo(
    () =>
      recipe
        ? getIngredientActionItems(recipe.ingredients).filter(
          ({ action }) => action.step_number === currentStep?.step_number
          )
        : [],
    [recipe, currentStep]
  );
  const scaledIngredients = useMemo(
    () => (recipe ? scaleIngredients(recipe.ingredients, recipe.original_servings, servings) : []),
    [recipe, servings]
  );

  const playServerSpeech = useCallback(
    async (text: string, language: "en-IN" | "hi-IN") => {
      setVoiceError(null);
      if ("speechSynthesis" in window) window.speechSynthesis.cancel();
      if (audioUrlRef.current) {
        URL.revokeObjectURL(audioUrlRef.current);
        audioUrlRef.current = null;
      }
      audioRef.current?.pause();
      try {
        const blob = await synthesizeCookingSpeech({ text, language });
        const url = URL.createObjectURL(blob);
        audioUrlRef.current = url;
        const audio = new Audio(url);
        audioRef.current = audio;
        audio.onplay = () => setSpeaking(true);
        audio.onended = () => setSpeaking(false);
        audio.onerror = () => {
          setSpeaking(false);
          setVoiceError("Hindi/English speech could not be played.");
        };
        await audio.play();
      } catch (error) {
        setSpeaking(false);
        setVoiceError(
          error instanceof Error ? error.message : "Speech service is temporarily unavailable."
        );
      }
    },
    []
  );

  const speakCurrentStep = useCallback(() => {
    if (!currentStep) return;
    const text = `Step ${currentStep.step_number}: ${currentStep.title}. ${
      currentStep.beginner_instruction || currentStep.original_instruction
    }`;
    if (voiceLanguage === "hi-IN") {
      void playServerSpeech(text, voiceLanguage);
      return;
    }
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = voiceLanguage;
    utterance.rate = 0.92;
    utterance.pitch = 1.04;
    utterance.onstart = () => setSpeaking(true);
    utterance.onend = () => setSpeaking(false);
    utterance.onerror = () => setSpeaking(false);
    window.speechSynthesis.speak(utterance);
  }, [currentStep, voiceLanguage, playServerSpeech]);

  useEffect(() => {
    if (voiceEnabled) speakCurrentStep();
    return () => {
      if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    };
  }, [voiceEnabled, stepIdx, voiceLanguage, speakCurrentStep]);

  const toggleVoice = () => {
    if (voiceEnabled) {
      window.speechSynthesis?.cancel();
      audioRef.current?.pause();
      setSpeaking(false);
      setVoiceEnabled(false);
      return;
    }
    setVoiceEnabled(true);
  };

  const speakVisualFeedback = useCallback(
    (response: CookingCheckResponse) => {
      if (!voiceEnabled) return;
      const analysis = response.analysis;
      const parts = [
        analysis.recommended_next_action,
        analysis.recovery_suggestion,
        analysis.safety_note,
      ].filter((part): part is string => Boolean(part?.trim()));
      if (parts.length === 0) return;
      if (voiceLanguage === "hi-IN") {
        void playServerSpeech(parts.join(". "), voiceLanguage);
        return;
      }
      if (!("speechSynthesis" in window)) return;
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(parts.join(". "));
      utterance.lang = voiceLanguage;
      utterance.rate = 0.93;
      utterance.pitch = 1.02;
      utterance.onstart = () => setSpeaking(true);
      utterance.onend = () => setSpeaking(false);
      utterance.onerror = () => setSpeaking(false);
      window.speechSynthesis.speak(utterance);
    },
    [voiceEnabled, voiceLanguage, playServerSpeech]
  );

  const resetStepTracking = (nextState: CookingState) => {
    setCookingState(nextState);
    setReadyCount(0);
    setObservationsHistory([]);
    setLastCheck(null);
    setCheckError(null);
    setFeedbackResult(null);
    setFeedbackError(null);
  };

  const goToStep = (nextIdx: number) => {
    if (!recipe) return;
    if (nextIdx >= recipe.steps.length) {
      setCookingState("completed");
      stopCamera();
      return;
    }
    const clamped = Math.max(0, nextIdx);
    setStepIdx(clamped);
    resetStepTracking("in_progress");
  };

  const sendImageBase64ForCheck = useCallback(
    async (base64DataUrl: string, mimeType = "image/jpeg") => {
      if (!recipe || !currentStep || checking) return;
      setChecking(true);
      setCheckError(null);
      setLastSnapshotUrl(base64DataUrl);
      if (cookingState === "not_started") setCookingState("in_progress");

      try {
        const res = await checkCookingFrame({
          recipe_id: recipe.recipe_id,
          step_number: currentStep.step_number,
          image_base64: base64DataUrl,
          image_mime_type: mimeType,
          current_state: cookingState,
          consecutive_ready_count: readyCount,
          previous_observations: observationsHistory,
        });
        setLastCheck(res);
        setCookingState(res.suggested_state);
        setReadyCount(res.consecutive_ready_count);
        if (res.analysis.detected_observations.length > 0) {
          setObservationsHistory((prev) =>
            [...prev, ...res.analysis.detected_observations].slice(-5)
          );
        }
        speakVisualFeedback(res);
      } catch (err) {
        setCheckError(err instanceof Error ? err.message : "Visual check failed.");
      } finally {
        setChecking(false);
      }
    },
    [
      recipe,
      currentStep,
      checking,
      cookingState,
      readyCount,
      observationsHistory,
      speakVisualFeedback,
    ]
  );

  const captureAndCheck = useCallback(async () => {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    if (!video || !canvas || !cameraActive) {
      setCheckError("Enable your camera first or upload a photo snapshot.");
      return;
    }
    if (video.videoWidth === 0 || video.videoHeight === 0) {
      setCheckError("Camera stream is still warming up. Wait a moment and try again.");
      return;
    }

    // Resize frame to keep upload fast & lightweight (never continuously stream video)
    const maxWidth = 640;
    const scale = Math.min(1, maxWidth / video.videoWidth);
    const width = Math.round(video.videoWidth * scale);
    const height = Math.round(video.videoHeight * scale);
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(video, 0, 0, width, height);
    const dataUrl = canvas.toDataURL("image/jpeg", 0.72);
    await sendImageBase64ForCheck(dataUrl, "image/jpeg");
  }, [cameraActive, sendImageBase64ForCheck]);

  useEffect(() => {
    if (!cameraActive || cookingState === "completed") return;
    const timer = window.setTimeout(() => {
      if (!checking) captureAndCheck();
    }, 900);
    return () => window.clearTimeout(timer);
  }, [cameraActive, stepIdx]);

  // Snapshot check every 20 seconds while the live companion is active.
  useEffect(() => {
    if (!periodicEnabled || !cameraActive || cookingState === "completed") return;
    const id = window.setInterval(() => {
      if (!checking) {
        captureAndCheck();
      }
    }, 20000);
    return () => window.clearInterval(id);
  }, [periodicEnabled, cameraActive, cookingState, checking, captureAndCheck]);

  const handleSnapshotUpload = (file: File | null) => {
    if (!file) return;
    if (!file.type.startsWith("image/")) {
      setCheckError("Please choose an image file (JPG, PNG, or WebP).");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      const rawUrl = String(reader.result || "");
      // Compress via canvas before sending
      const img = new Image();
      img.onload = () => {
        const canvas = canvasRef.current;
        if (!canvas) return;
        const maxWidth = 720;
        const scale = Math.min(1, maxWidth / img.width);
        canvas.width = Math.round(img.width * scale);
        canvas.height = Math.round(img.height * scale);
        const ctx = canvas.getContext("2d");
        if (!ctx) return;
        ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
        const compressed = canvas.toDataURL("image/jpeg", 0.78);
        sendImageBase64ForCheck(compressed, "image/jpeg");
      };
      img.src = rawUrl;
    };
    reader.readAsDataURL(file);
  };

  const askRecoveryHelp = async (issueType?: string, customText?: string) => {
    if (!recipe || !currentStep) return;
    const text = (customText ?? feedbackText).trim();
    if (!text) return;
    setFeedbackLoading(true);
    setFeedbackError(null);
    try {
      const res = await submitCookingFeedback({
        recipe_id: recipe.recipe_id,
        step_number: currentStep.step_number,
        issue_type: issueType,
        manual_description: text,
      });
      setFeedbackResult(res);
      setCookingState("needs_attention");
    } catch (err) {
      setFeedbackError(err instanceof Error ? err.message : "Could not get recovery guidance.");
    } finally {
      setFeedbackLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="py-24 flex flex-col items-center gap-3 text-ink-muted">
        <Loader2 className="w-7 h-7 animate-spin text-forest" />
        <p className="text-sm">Preparing cooking assistant...</p>
      </div>
    );
  }

  if (loadError || !recipe || !currentStep) {
    return (
      <div className="max-w-xl mx-auto px-4 py-16 text-center space-y-4">
        <p className="text-red-700 font-semibold">{loadError || "Recipe has no steps yet."}</p>
        <Link to="/recipes" className="btn-secondary">
          <ArrowLeft className="w-4 h-4" /> Back to Library
        </Link>
      </div>
    );
  }

  const totalSteps = recipe.steps.length;
  const progressPct =
    cookingState === "completed" ? 100 : Math.round(((stepIdx + 1) / totalSteps) * 100);
  const stateMeta = COOKING_STATE_META[cookingState];

  return (
    <div className="cooking-shell -mx-4 sm:-mx-6 lg:-mx-8 px-4 sm:px-6 lg:px-8 py-8 sm:py-12 animate-fade-in">
      <div className="max-w-7xl mx-auto space-y-6">
      <canvas ref={canvasRef} className="hidden" />

      {/* Top Navigation & Progress */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="space-y-0.5">
          <Link
            to={`/recipes/${recipe.recipe_id}`}
            className="inline-flex items-center gap-1 text-xs font-semibold text-ink-muted hover:text-forest"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Back to full recipe book
          </Link>
          <h1 className="font-display text-3xl sm:text-4xl font-semibold text-ink">
            {recipe.title}
          </h1>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/8 p-1">
            <button
              type="button"
              onClick={toggleVoice}
              className="inline-flex items-center gap-2 rounded-full px-2.5 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-white/12"
            >
              {voiceEnabled ? <Volume2 className="w-4 h-4" /> : <VolumeX className="w-4 h-4" />}
              {voiceEnabled ? "AI voice on" : "Enable AI voice"}
            </button>
            <select
              aria-label="AI voice language"
              value={voiceLanguage}
              onChange={(e) => setVoiceLanguage(e.target.value as "en-IN" | "hi-IN")}
              className="rounded-full border-0 bg-[#2b2521] px-2.5 py-1.5 text-[0.68rem] font-semibold text-[#f8f1e7] outline-none focus:ring-1 focus:ring-[#eaa84a]"
            >
              <option value="en-IN">English</option>
              <option value="hi-IN">Hindi</option>
            </select>
          </div>
          <span
            className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold border ${stateMeta.classes}`}
          >
            {stateMeta.label}
          </span>
          <div className="inline-flex items-center gap-1.5 bg-card border border-line rounded-xl px-2.5 py-1.5 text-xs">
            <Users className="w-3.5 h-3.5 text-ink-muted" />
            <button
              type="button"
              onClick={() => setServings((s) => Math.max(1, s - 1))}
              className="w-5 h-5 rounded hover:bg-parchment flex items-center justify-center"
              aria-label="Decrease servings"
            >
              <Minus className="w-3 h-3" />
            </button>
            <span className="font-bold w-4 text-center">{servings}</span>
            <button
              type="button"
              onClick={() => setServings((s) => Math.min(24, s + 1))}
              className="w-5 h-5 rounded hover:bg-parchment flex items-center justify-center"
              aria-label="Increase servings"
            >
              <Plus className="w-3 h-3" />
            </button>
          </div>
          <button
            type="button"
            onClick={() => setShowIngredients((v) => !v)}
            className="btn-secondary py-1.5 px-3 text-xs"
          >
            {showIngredients ? "Hide Ingredients" : `Ingredients (${recipe.ingredients.length})`}
          </button>
        </div>
      </div>

      {recipe.is_sample && <SampleBanner />}

      {/* Progress Bar */}
      <div className="space-y-1.5">
        <div className="flex items-center justify-between text-xs text-ink-muted font-medium">
          <span>
            {cookingState === "completed"
              ? "All steps completed"
              : `Step ${stepIdx + 1} of ${totalSteps}`}
          </span>
          <span>{progressPct}%</span>
        </div>

        <section
          className="cooking-hero relative overflow-hidden rounded-[1.75rem] border border-white/10"
          style={{
            backgroundImage: `linear-gradient(90deg, rgba(23,19,16,.97) 0%, rgba(23,19,16,.82) 48%, rgba(23,19,16,.48) 100%), url("${COOKING_KITCHEN_IMAGE}")`,
          }}
        >
          <div className="absolute inset-0 cooking-hero-glow" />
          <div className="relative min-h-[20rem] sm:min-h-[22rem] flex flex-col items-center justify-center text-center px-6 py-10">
            <div className={`ai-voice-orb ${speaking ? "is-speaking" : ""}`}>
              <span className="ai-voice-ring ai-voice-ring-one" />
              <span className="ai-voice-ring ai-voice-ring-two" />
              <span className="relative w-16 h-16 rounded-full bg-[#eaa84a] text-[#241c16] flex items-center justify-center shadow-[0_0_45px_rgba(234,168,74,.32)]">
                <Mic2 className="w-7 h-7" />
              </span>
            </div>
            <p className="mt-5 text-[0.68rem] font-bold uppercase tracking-[0.24em] text-[#eaa84a]">
              AI cooking companion
            </p>
            <h2 className="font-display text-3xl sm:text-4xl font-semibold text-white mt-2">
              {checking
                ? "I'm checking your pan..."
                : speaking
                ? "I'm guiding you now."
                : lastCheck
                ? "Here's what I see."
                : "Let's cook together."}
            </h2>
            <p className="text-sm sm:text-base text-white/72 max-w-xl mt-3 leading-relaxed">
              {checking
                ? "Comparing the live snapshot with this recipe step and looking for safety concerns."
                : lastCheck
                ? lastCheck.analysis.recommended_next_action
                : voiceEnabled
                ? "Your AI companion is reading this step aloud. Keep the camera nearby for visual checks."
                : "Turn on AI voice and I'll read each step clearly while you cook."}
            </p>
            {voiceError && (
              <p className="mt-3 rounded-full bg-red-950/55 px-4 py-2 text-xs text-red-100">
                {voiceError}
              </p>
            )}
            <div className="mt-5 flex flex-wrap items-center justify-center gap-2">
              <button
                type="button"
                onClick={toggleVoice}
                className="inline-flex items-center gap-2 rounded-full bg-[#f8f1e7] px-5 py-2.5 text-sm font-semibold text-[#241c16] shadow-soft transition-all hover:bg-white hover:-translate-y-px"
              >
                {voiceEnabled ? <VolumeX className="w-4 h-4" /> : <Volume2 className="w-4 h-4" />}
                {voiceEnabled ? "Mute AI voice" : "Hear this step"}
              </button>
              <select
                aria-label="AI voice language"
                value={voiceLanguage}
                onChange={(e) => setVoiceLanguage(e.target.value as "en-IN" | "hi-IN")}
                className="rounded-full border border-white/18 bg-white/10 px-4 py-2.5 text-xs font-semibold text-white outline-none backdrop-blur-sm focus:ring-1 focus:ring-[#eaa84a]"
              >
                <option value="en-IN" className="text-[#241c16]">English</option>
                <option value="hi-IN" className="text-[#241c16]">Hindi</option>
              </select>
            </div>
          </div>
        </section>
        <div className="h-2 rounded-full bg-parchment overflow-hidden">
          <div
            className="h-full rounded-full bg-forest transition-all duration-300"
            style={{ width: `${progressPct}%` }}
          />
        </div>
      </div>

      {/* Collapsible Ingredients Panel */}
      {showIngredients && (
        <div className="cookbook-card p-4 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-display text-lg font-bold text-ink">
              Ingredients for {servings} serving{servings === 1 ? "" : "s"}
            </h2>
            <p className="text-[11px] text-ink-muted">
              Only exact numeric values scale. Qualitative amounts stay unchanged.
            </p>
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-2 pt-1">
            {scaledIngredients.map((ing) => (
              <div
                key={ing.ingredient_id}
                className="rounded-lg bg-cream border border-line px-3 py-2 text-xs"
              >
                <div className="flex justify-between gap-2 font-semibold text-ink">
                  <span>{ing.name}</span>
                  <span className={ing.isScaledNow ? "text-terracotta-dark" : "text-forest"}>
                    {ing.scaledDisplay}
                  </span>
                </div>
                <p className="text-ink-muted italic truncate mt-0.5">
                  “{ing.original_spoken_description}”
                </p>
              </div>
            ))}
          </div>
        </div>
      )}

      {cookingState === "completed" ? (
        <div className="cookbook-card p-10 text-center space-y-4">
          <span className="w-16 h-16 rounded-full bg-forest text-white inline-flex items-center justify-center shadow-warm">
            <CheckCircle2 className="w-8 h-8" />
          </span>
          <h2 className="font-display text-3xl font-bold text-ink">
            Well cooked — enjoy your {recipe.title}!
          </h2>
          <p className="text-sm text-ink-muted max-w-md mx-auto">
            You completed all {totalSteps} steps with full control over every transition. Taste,
            adjust garnish if you like, and remember you can revisit any step anytime.
          </p>
          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <button
              type="button"
              onClick={() => {
                setStepIdx(0);
                resetStepTracking("in_progress");
              }}
              className="btn-secondary"
            >
              <RefreshCw className="w-4 h-4" /> Cook Again
            </button>
            <Link to={`/recipes/${recipe.recipe_id}`} className="btn-primary">
              View Full Recipe Book
            </Link>
          </div>
        </div>
      ) : (
        <div className="grid lg:grid-cols-12 gap-6 items-start">
          {/* Left: Current Step Guidance */}
          <div className="lg:col-span-6 space-y-4">
            <div className="cookbook-card p-5 sm:p-6 space-y-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <span className="text-xs font-semibold uppercase tracking-wider text-terracotta">
                    Current Step #{currentStep.step_number}
                  </span>
                  <h2 className="font-display text-2xl sm:text-3xl font-bold text-ink mt-0.5 leading-tight">
                    {currentStep.title}
                  </h2>
                </div>
                <ProvenanceBadge provenance={currentStep.provenance} short />
              </div>

              <div className="rounded-xl bg-forest-soft/50 border border-forest/15 p-3.5 space-y-1">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-forest">
                  Original cook said
                </p>
                <p className="text-base sm:text-lg font-medium italic text-ink leading-relaxed">
                  “{currentStep.original_instruction}”
                </p>
              </div>

              {currentStep.beginner_instruction && (
                <div className="rounded-xl bg-cream border border-dashed border-turmeric/60 p-3.5 space-y-1">
                  <div className="flex items-center justify-between">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-[#7E570E]">
                      Clear step-by-step guide
                    </p>
                    <ProvenanceBadge provenance="ai_suggestion" short />
                  </div>
                  <p className="text-base sm:text-lg text-ink leading-relaxed">
                    {currentStep.beginner_instruction}
                  </p>
                </div>
              )}

              {/* Expected stage & Reference Frame */}
              {(currentStep.expected_stage_description || currentStep.visual_cues.length > 0) && (
                <div className="space-y-2">
                  <p className="text-xs font-semibold text-ink inline-flex items-center gap-1.5">
                    <Eye className="w-3.5 h-3.5 text-terracotta" />
                    Expected cooking stage
                  </p>
                  {currentStep.expected_stage_description && (
                    <p className="text-xs text-ink-muted leading-relaxed">
                      {currentStep.expected_stage_description}
                    </p>
                  )}
                  <div className="flex flex-wrap gap-1.5">
                    {currentStep.visual_cues.map((c, i) => (
                      <span
                        key={i}
                        className="px-2.5 py-1 rounded-lg bg-terracotta-soft text-terracotta-dark text-[11px] font-medium"
                      >
                        {c.description}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {currentStepIngredientActions.map(({ ingredient, action }) => (
                <div
                  key={ingredient.ingredient_id}
                  className="rounded-xl overflow-hidden border border-forest/20 bg-forest-soft/35"
                >
                  <div className="p-3.5 space-y-1">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-forest">
                      Exact {ingredient.name} action
                    </p>
                    <p className="text-xs text-ink italic">
                      “{action.original_spoken_description}”
                    </p>
                    <p className="text-[11px] text-ink-muted">
                      Audio{" "}
                      {action.audio_timestamp_sec != null
                        ? formatTimestamp(action.audio_timestamp_sec)
                        : "timestamp unavailable"}
                      {" · "}Source frame{" "}
                      {action.action_frame_timestamp_sec != null
                        ? formatTimestamp(action.action_frame_timestamp_sec)
                        : "timestamp unavailable"}
                    </p>
                    <p className="text-[11px] text-ink-muted">
                      Visual quantity:{" "}
                      {action.visual_quantity_assessment === "estimated" &&
                      action.visual_quantity_estimate != null
                        ? `~${formatQuantity(action.visual_quantity_estimate)} ${
                            action.visual_quantity_unit || ""
                          }`.trim()
                        : action.visual_quantity_assessment === "range" &&
                          action.visual_quantity_range_min != null &&
                          action.visual_quantity_range_max != null
                        ? `${formatQuantity(action.visual_quantity_range_min)}–${formatQuantity(
                            action.visual_quantity_range_max
                          )} ${action.visual_quantity_unit || ""}`.trim()
                        : "Not measurable from video."}
                    </p>
                  </div>
                  <div className="px-3.5 pb-3.5 text-[11px] text-ink-muted">
                    Ingredient timing is shown here without a separate source-frame image.
                  </div>
                </div>
              ))}

              {/* Manual Navigation Controls */}
              <div className="flex items-center justify-between gap-3 pt-3 border-t border-line/70">
                <button
                  type="button"
                  onClick={() => goToStep(stepIdx - 1)}
                  disabled={stepIdx === 0}
                  className="btn-secondary py-2.5 px-4"
                >
                  <ArrowLeft className="w-4 h-4" />
                  Previous
                </button>

                <button
                  type="button"
                  onClick={() => goToStep(stepIdx + 1)}
                  className={
                    cookingState === "ready_for_next_step"
                      ? "btn-primary py-2.5 px-5 ring-2 ring-forest/30"
                      : "btn-primary py-2.5 px-5"
                  }
                >
                  {stepIdx === totalSteps - 1 ? "Finish Dish" : "Next Step"}
                  <ArrowRight className="w-4 h-4" />
                </button>
              </div>

              {cookingState === "ready_for_next_step" && (
                <p className="text-xs text-forest font-semibold bg-forest-soft rounded-lg px-3 py-2 flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 shrink-0" />
                  Multiple checks look ready! Confirm with “Next Step” only when you agree it’s done.
                </p>
              )}
            </div>

            {/* Quick Recovery Help Drawer */}
            <div className="cookbook-card p-5 space-y-3">
              <button
                type="button"
                onClick={() => setFeedbackOpen((v) => !v)}
                className="w-full flex items-center justify-between text-left"
              >
                <span className="inline-flex items-center gap-2 font-semibold text-sm text-ink">
                  <ShieldAlert className="w-4 h-4 text-terracotta" />
                  Need quick recovery help?
                </span>
                <span className="text-xs font-semibold text-terracotta">
                  {feedbackOpen ? "Hide" : "Open"}
                </span>
              </button>

              {feedbackOpen && (
                <div className="space-y-3 pt-2 border-t border-line/60">
                  <div className="flex flex-wrap gap-1.5">
                    {QUICK_ISSUES.map((issue) => (
                      <button
                        key={issue.key}
                        type="button"
                        disabled={feedbackLoading}
                        onClick={() => askRecoveryHelp(issue.key, issue.label)}
                        className="px-2.5 py-1 rounded-full border border-line bg-cream hover:bg-terracotta-soft hover:border-terracotta/30 text-xs font-medium text-ink transition-colors"
                      >
                        {issue.label}
                      </button>
                    ))}
                  </div>
                  <div className="flex gap-2">
                    <input
                      type="text"
                      value={feedbackText}
                      onChange={(e) => setFeedbackText(e.target.value)}
                      placeholder="Describe what you see or smell..."
                      className="flex-1 px-3 py-2 rounded-xl border border-line bg-cream text-xs focus:outline-none focus:ring-2 focus:ring-forest/25"
                    />
                    <button
                      type="button"
                      disabled={feedbackLoading || !feedbackText.trim()}
                      onClick={() => askRecoveryHelp(undefined, feedbackText)}
                      className="btn-accent py-2 px-3.5 text-xs"
                    >
                      {feedbackLoading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : "Help"}
                    </button>
                  </div>
                  {feedbackError && (
                    <p className="text-xs text-red-700">{feedbackError}</p>
                  )}
                  {feedbackResult && (
                    <div className="rounded-xl bg-turmeric-soft/65 border border-turmeric/40 p-3 space-y-1.5 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-[#7E570E]">Recovery suggestion</span>
                        <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-card border border-line text-ink-muted">
                          {feedbackResult.source === "gemini" ? "Gemini AI" : "Built-in Guide"}
                        </span>
                      </div>
                      <p className="text-ink leading-relaxed">{feedbackResult.guidance}</p>
                      {feedbackResult.suggested_actions.length > 0 && (
                        <ul className="list-disc pl-4 space-y-0.5 text-ink">
                          {feedbackResult.suggested_actions.map((a, i) => (
                            <li key={i}>{a}</li>
                          ))}
                        </ul>
                      )}
                      {feedbackResult.safety_note && (
                        <p className="text-red-700 font-medium pt-0.5">
                          Safety: {feedbackResult.safety_note}
                        </p>
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>

          {/* Right: Live Camera & Visual Check */}
          <div className="lg:col-span-6 space-y-4">
            <div className="cookbook-card p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-display text-xl font-bold text-ink">Live Pan Check</h2>
                  <p className="text-xs text-ink-muted">
                    Sends a compressed snapshot for checks — never streams video continuously.
                  </p>
                </div>
                {!cameraActive ? (
                  <button type="button" onClick={enableCamera} className="btn-primary py-2 px-4 text-xs">
                    <Camera className="w-4 h-4" />
                    Start Live Companion
                  </button>
                ) : (
                  <button type="button" onClick={stopCamera} className="btn-secondary py-2 px-3 text-xs">
                    <CameraOff className="w-4 h-4" />
                    Stop Camera
                  </button>
                )}
              </div>

              {/* Camera preview / empty state */}
              <div className="relative rounded-2xl overflow-hidden bg-ink aspect-video flex items-center justify-center border border-line">
                {cameraActive ? (
                  <>
                    <video
                      ref={videoRef}
                      playsInline
                      muted
                      autoPlay
                      className="w-full h-full object-cover"
                    />
                    {!cameraReady && (
                      <div className="absolute inset-0 bg-ink/70 flex flex-col items-center justify-center gap-2 text-white">
                        <Loader2 className="w-6 h-6 animate-spin" />
                        <p className="text-xs font-semibold">Starting camera preview...</p>
                      </div>
                    )}
                  </>
                ) : lastSnapshotUrl ? (
                  <img
                    src={lastSnapshotUrl}
                    alt="Last captured cooking snapshot"
                    className="w-full h-full object-cover"
                  />
                ) : (
                  <div className="text-center text-cream/85 px-6 space-y-2">
                    <Camera className="w-10 h-10 mx-auto opacity-75" />
                    <p className="text-sm font-semibold">Camera is off</p>
                    <p className="text-xs text-cream/65 max-w-xs">
                      Click “Enable Camera” to grant permission, or upload a photo of your pan to
                      test Gemini visual feedback.
                    </p>
                  </div>
                )}

                {checking && (
                  <div className="absolute top-3 left-3 inline-flex items-center gap-2 rounded-full bg-ink/85 px-3 py-2 text-xs font-semibold text-white shadow-soft backdrop-blur-sm">
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>Checking your pan...</span>
                  </div>
                )}
              </div>

              {cameraError && (
                <div className="rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-red-700 flex items-start gap-2">
                  <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>{cameraError}</span>
                </div>
              )}

              {/* Action bar */}
              <div className="flex flex-wrap items-center gap-2.5">
                <button
                  type="button"
                  onClick={captureAndCheck}
                  disabled={!cameraActive || checking}
                  className="btn-accent flex-1 py-2.5"
                >
                  {checking ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Sparkles className="w-4 h-4" />
                  )}
                  Check Again
                </button>

                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/*"
                  className="hidden"
                  onChange={(e) => {
                    handleSnapshotUpload(e.target.files?.[0] || null);
                    e.currentTarget.value = "";
                  }}
                />
                <button
                  type="button"
                  disabled={checking}
                  onClick={() => fileInputRef.current?.click()}
                  className="btn-secondary py-2.5 px-3.5 text-xs"
                  title="Upload a photo of your pan instead of using the webcam"
                >
                  <Upload className="w-4 h-4" />
                  Upload Photo
                </button>
              </div>

              {/* Optional periodic check */}
              {cameraActive && (
                <label className="flex items-center justify-between gap-2 rounded-xl bg-parchment/50 border border-line px-3.5 py-2.5 text-xs cursor-pointer">
                  <span className="text-ink">
                    Live companion checks <span className="text-ink-muted">(every 20 seconds)</span>
                  </span>
                  <input
                    type="checkbox"
                    checked={periodicEnabled}
                    onChange={(e) => setPeriodicEnabled(e.target.checked)}
                    className="rounded border-line text-forest focus:ring-forest"
                  />
                </label>
              )}

              {checkError && (
                <div className="rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-red-700 flex items-start gap-2">
                  <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>{checkError}</span>
                </div>
              )}

              {/* Gemini Visual Assessment Feedback */}
              {lastCheck && (
                <div className="rounded-2xl border border-line bg-cream p-4 space-y-3 animate-fade-in">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-ink inline-flex items-center gap-1.5">
                      <Sparkles className="w-3.5 h-3.5 text-terracotta" />
                      Visual Feedback
                    </span>
                    <div className="flex items-center gap-1.5">
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold uppercase tracking-wide ${
                          lastCheck.analysis.assessment === "ready"
                            ? "bg-forest-soft text-forest"
                            : lastCheck.analysis.assessment === "overcooked"
                            ? "bg-red-100 text-red-700"
                            : lastCheck.analysis.assessment === "uncertain"
                            ? "bg-parchment text-ink-muted"
                            : "bg-turmeric-soft text-[#7E570E]"
                        }`}
                      >
                        {lastCheck.analysis.assessment.replace("_", " ")}
                      </span>
                      <span className="text-[11px] text-ink-muted">
                        conf: {lastCheck.analysis.confidence}
                      </span>
                    </div>
                  </div>

                  {(!lastCheck.analysis.cooking_area_visible ||
                    !lastCheck.analysis.stage_can_be_assessed) && (
                    <div className="rounded-lg bg-turmeric-soft border border-turmeric/40 p-2.5 text-xs text-[#6D4B0B] flex items-start gap-2">
                      <HelpCircle className="w-4 h-4 shrink-0 mt-0.5" />
                      <p>
                        {lastCheck.analysis.camera_adjustment_hint ||
                          "I cannot clearly see the pan or food. Reposition your camera slightly closer with better light, or use the manual recovery guide."}
                      </p>
                    </div>
                  )}

                  <p className="text-sm font-semibold text-ink leading-relaxed">
                    {lastCheck.analysis.recommended_next_action}
                  </p>

                  {lastCheck.analysis.detected_observations.length > 0 && (
                    <ul className="list-disc pl-5 text-xs text-ink-muted space-y-0.5">
                      {lastCheck.analysis.detected_observations.map((obs, i) => (
                        <li key={i}>{obs}</li>
                      ))}
                    </ul>
                  )}

                  {lastCheck.analysis.recovery_suggestion && (
                    <p className="rounded-lg bg-terracotta-soft/70 border border-terracotta/25 px-3 py-2 text-xs text-terracotta-dark">
                      <strong>Recovery suggestion:</strong> {lastCheck.analysis.recovery_suggestion}
                    </p>
                  )}

                  {lastCheck.analysis.safety_note && (
                    <p className="rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700 font-medium">
                      Safety note: {lastCheck.analysis.safety_note}
                    </p>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-ink-subtle pt-1 border-t border-line/60">
                    <span>
                      Model: {lastCheck.model_used} · Ready checks: {lastCheck.consecutive_ready_count}/2
                    </span>
                    {lastCheck.analysis.needs_another_image && <span>Check again in a moment</span>}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
      </div>
    </div>
  );
};
