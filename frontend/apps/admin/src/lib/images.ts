// Pictures of own layouts (element "image"): the library on the server
// (/api/studio/images) and the size a new element gets.

import { api, ApiError, errorDetail } from "./api";
import { CANVAS_H, CANVAS_W } from "./editor/geometry";
import { t } from "./i18n.svelte";

export interface OverlayImage {
  id: string;
  name: string;
  media_type: string;
  size: number;
  created_at: string;
  /** Names of the layouts that show it. */
  used_by: string[];
}

export interface Size {
  w: number;
  h: number;
}

export const IMAGE_TYPES = ["image/png", "image/jpeg", "image/webp", "image/gif"];
export const MAX_IMAGE_BYTES = 10 * 1024 * 1024;

export const imageUrl = (id: string): string => `/overlay-images/${id}`;

export const listImages = (): Promise<OverlayImage[]> => api<OverlayImage[]>("/api/studio/images");

export async function uploadImage(file: File): Promise<OverlayImage> {
  if (file.size > MAX_IMAGE_BYTES) throw new ApiError(413, "too large", "too_large");
  const response = await fetch(`/api/studio/images?name=${encodeURIComponent(file.name)}`, {
    method: "POST",
    body: file,
    credentials: "same-origin",
  });
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const code = (body as { detail?: { code?: string } } | null)?.detail?.code ?? null;
    throw new ApiError(response.status, errorDetail(body, response.statusText), code, body);
  }
  return body as OverlayImage;
}

/** Why a file was not taken, for a message. */
export function uploadProblem(file: File, e: unknown): string {
  const code = e instanceof ApiError ? e.code : null;
  const known = code === "too_large" || code === "bad_type" || code === "too_many";
  return `${file.name}: ${known ? t(`studio.image_${code}`) : e instanceof ApiError ? e.detail : String(e)}`;
}

/** The real size of a stored picture (null: it does not load). */
export function measureImage(id: string): Promise<Size | null> {
  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => resolve(img.naturalWidth && img.naturalHeight ? { w: img.naturalWidth, h: img.naturalHeight } : null);
    img.onerror = () => resolve(null);
    img.src = imageUrl(id);
  });
}

/** Real size, made smaller until it covers at most 60 % of the stage; never
 *  below the smallest element. */
export function startSize(size: Size | null): Size {
  if (!size || size.w <= 0 || size.h <= 0) return { w: 480, h: 270 };
  const f = Math.min(1, (CANVAS_W * 0.6) / size.w, (CANVAS_H * 0.6) / size.h);
  return { w: Math.max(8, Math.round(size.w * f)), h: Math.max(8, Math.round(size.h * f)) };
}

/** Layer name from a file name: no extension, no more than a name may have. */
export const layerName = (file: string): string => file.replace(/\.[a-z0-9]{1,5}$/i, "").trim().slice(0, 48);
