import type {
  CookingCheckResponse,
  CookingFeedbackResponse,
  CookingState,
  HealthResponse,
  PresignUploadResponse,
  Recipe,
  RecipeListItem,
  StatusResponse,
} from "../types";

const RAW_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || "";
export const API_BASE_URL = RAW_BASE.replace(/\/+$/, "");

function apiUrl(path: string): string {
  return `${API_BASE_URL}${path}`;
}

async function handleJsonResponse<T>(resp: Response): Promise<T> {
  if (!resp.ok) {
    let detail = `Request failed (${resp.status})`;
    try {
      const data = (await resp.json()) as { detail?: string };
      if (data?.detail) detail = data.detail;
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(detail);
  }
  return (await resp.json()) as T;
}

export async function fetchHealth(): Promise<HealthResponse> {
  const resp = await fetch(apiUrl("/api/health"));
  return handleJsonResponse<HealthResponse>(resp);
}

export async function requestPresignedUpload(params: {
  filename: string;
  content_type: string;
  size_bytes: number;
}): Promise<PresignUploadResponse> {
  const resp = await fetch(apiUrl("/api/upload/presign"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  return handleJsonResponse<PresignUploadResponse>(resp);
}

export function uploadFileWithProgress(params: {
  uploadUrl: string;
  file: File;
  headers: Record<string, string>;
  onProgress: (percent: number) => void;
  signal?: AbortSignal;
}): Promise<void> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", params.uploadUrl, true);

    Object.entries(params.headers).forEach(([k, v]) => {
      xhr.setRequestHeader(k, v);
    });

    xhr.upload.onprogress = (evt) => {
      if (evt.lengthComputable && evt.total > 0) {
        params.onProgress(Math.round((evt.loaded / evt.total) * 100));
      }
    };

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        params.onProgress(100);
        resolve();
      } else {
        let message = `Video upload failed (${xhr.status}).`;
        try {
          const parsed = JSON.parse(xhr.responseText) as { detail?: string };
          if (parsed?.detail) message = parsed.detail;
        } catch {
          // ignore
        }
        reject(new Error(message));
      }
    };

    xhr.onerror = () => reject(new Error("Network error while uploading video. Check backend/CORS settings."));
    xhr.onabort = () => reject(new Error("Upload cancelled."));

    if (params.signal) {
      params.signal.addEventListener("abort", () => xhr.abort(), { once: true });
    }

    xhr.send(params.file);
  });
}

export async function createRecipeJob(payload: {
  recipe_id: string;
  object_key: string;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  title_hint?: string;
  language_hint?: string;
  servings_hint?: number;
}): Promise<Recipe> {
  const resp = await fetch(apiUrl("/api/recipes"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleJsonResponse<Recipe>(resp);
}

export async function fetchRecipes(): Promise<RecipeListItem[]> {
  const resp = await fetch(apiUrl("/api/recipes"));
  return handleJsonResponse<RecipeListItem[]>(resp);
}

export async function fetchRecipe(recipeId: string): Promise<Recipe> {
  const resp = await fetch(apiUrl(`/api/recipes/${encodeURIComponent(recipeId)}`));
  return handleJsonResponse<Recipe>(resp);
}

export async function fetchRecipeStatus(recipeId: string): Promise<StatusResponse> {
  const resp = await fetch(apiUrl(`/api/recipes/${encodeURIComponent(recipeId)}/status`));
  return handleJsonResponse<StatusResponse>(resp);
}

export async function retryRecipe(recipeId: string): Promise<StatusResponse> {
  const resp = await fetch(apiUrl(`/api/recipes/${encodeURIComponent(recipeId)}/retry`), {
    method: "POST",
  });
  return handleJsonResponse<StatusResponse>(resp);
}

export async function deleteRecipe(recipeId: string): Promise<void> {
  const resp = await fetch(apiUrl(`/api/recipes/${encodeURIComponent(recipeId)}`), {
    method: "DELETE",
  });
  await handleJsonResponse<{ deleted: boolean }>(resp);
}

export async function checkCookingFrame(payload: {
  recipe_id: string;
  step_number: number;
  image_base64: string;
  image_mime_type: string;
  current_state: CookingState;
  consecutive_ready_count: number;
  previous_observations: string[];
  user_note?: string;
}): Promise<CookingCheckResponse> {
  const resp = await fetch(apiUrl("/api/cooking/check"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleJsonResponse<CookingCheckResponse>(resp);
}

export async function submitCookingFeedback(payload: {
  recipe_id: string;
  step_number: number;
  issue_type?: string;
  manual_description: string;
}): Promise<CookingFeedbackResponse> {
  const resp = await fetch(apiUrl("/api/cooking/feedback"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleJsonResponse<CookingFeedbackResponse>(resp);
}

export async function synthesizeCookingSpeech(payload: {
  text: string;
  language: "en-IN" | "hi-IN";
}): Promise<Blob> {
  const resp = await fetch(apiUrl("/api/cooking/speak"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!resp.ok) {
    let detail = `Speech request failed (${resp.status})`;
    try {
      const data = (await resp.json()) as { detail?: string };
      if (data?.detail) detail = data.detail;
    } catch {
      // Keep the status-based error when the response is not JSON.
    }
    throw new Error(detail);
  }
  return resp.blob();
}
