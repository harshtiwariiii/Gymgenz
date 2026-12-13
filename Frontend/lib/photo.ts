import { useEffect, useState } from "react";

const MAX_SIDE = 1024;

/** Phone photos are 3 to 12 MB; send at most 1024 px so the upload is quick on mobile data.
 * Drawing on a canvas also drops the file's metadata. If the browser can't read the file
 * (HEIC on a desktop, say) it goes as it is and the server explains. */
export async function shrink(file: File): Promise<Blob> {
  try {
    const bitmap = await createImageBitmap(file);
    const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(bitmap.width * scale);
    canvas.height = Math.round(bitmap.height * scale);
    canvas.getContext("2d")?.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    bitmap.close();
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.9));
    if (blob) return blob;
  } catch {
    /* fall through */
  }
  return file;
}

/** The request options for sending a photo as the request body. */
export function photoBody(blob: Blob): RequestInit {
  return { method: "PUT", body: blob, headers: { "Content-Type": blob.type || "application/octet-stream" } };
}

/** True on phones and tablets, which get a separate "Take photo" button: Chrome on
 * Android 14 and later can open a plain image picker on the gallery only, with no
 * camera option, so the camera gets its own input (capture). */
export function useCanTakePhoto(): boolean {
  const [touch, setTouch] = useState(false);
  useEffect(() => setTouch(window.matchMedia("(pointer: coarse)").matches), []);
  return touch;
}
