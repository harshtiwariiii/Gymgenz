"use client";

import { useEffect, useRef, useState } from "react";
import { useWords } from "@/lib/i18n";
import { Button } from "@/components/ui";

const words = {
  en: {
    aim: "Hold the member's QR code in front of the camera", stop: "Close camera", starting: "Starting the camera…",
    denied: "The camera is blocked for this site. Allow it in the browser's site settings, then try again.",
    missing: "This device has no camera GymFlow can use. Type the name instead.",
    insecure: "The camera works only on a secure (https) address.",
  },
  hi: {
    aim: "सदस्य का QR कोड कैमरे के सामने रखें", stop: "कैमरा बंद करें", starting: "कैमरा चालू हो रहा है…",
    denied: "इस साइट के लिए कैमरा बंद है। ब्राउज़र की साइट सेटिंग में इसे चालू करें, फिर कोशिश करें।",
    missing: "इस डिवाइस में कैमरा नहीं मिला। नाम टाइप करके चेक-इन करें।",
    insecure: "कैमरा सिर्फ़ सुरक्षित (https) पते पर चलता है।",
  },
};

type Detector = { detect: (source: HTMLVideoElement) => Promise<{ rawValue: string }[]> };
type DetectorClass = { new (options: { formats: string[] }): Detector; getSupportedFormats?: () => Promise<string[]> };

const LOOK_EVERY_MS = 180;
const SAME_CODE_MS = 4000; // the card stays in view for a moment after it was read

/** Reads one picture of the video. Android's Chrome has a reader built in; iPhones and
 * laptops use jsQR, loaded only when the camera opens. */
async function makeReader(): Promise<(video: HTMLVideoElement) => Promise<string | null>> {
  const Native = (window as unknown as { BarcodeDetector?: DetectorClass }).BarcodeDetector;
  if (Native && (await Native.getSupportedFormats?.().catch((): string[] => []))?.includes("qr_code")) {
    const detector = new Native({ formats: ["qr_code"] });
    return async (video) => (await detector.detect(video))[0]?.rawValue ?? null;
  }
  const { default: jsQR } = await import("jsqr");
  const canvas = document.createElement("canvas");
  const context = canvas.getContext("2d", { willReadFrequently: true });
  return async (video) => {
    if (!context || !video.videoWidth) return null;
    const scale = Math.min(1, 640 / video.videoWidth);
    canvas.width = Math.round(video.videoWidth * scale);
    canvas.height = Math.round(video.videoHeight * scale);
    context.drawImage(video, 0, 0, canvas.width, canvas.height);
    const { data, width, height } = context.getImageData(0, 0, canvas.width, canvas.height);
    return jsQR(data, width, height, { inversionAttempts: "dontInvert" })?.data || null;
  };
}

/** The camera stays open between people, so a queue at the door moves. */
export function QrScanner({ onCode, onClose }: { onCode: (code: string) => void; onClose: () => void }) {
  const w = useWords(words);
  const video = useRef<HTMLVideoElement>(null);
  const report = useRef(onCode);
  const [state, setState] = useState<"starting" | "on" | "denied" | "missing" | "insecure">("starting");

  useEffect(() => { report.current = onCode; }, [onCode]);

  useEffect(() => {
    let stopped = false;
    let stream: MediaStream | null = null;
    let timer: ReturnType<typeof setTimeout>;
    let last = { code: "", at: 0 };

    async function start() {
      if (!navigator.mediaDevices?.getUserMedia) return setState(window.isSecureContext ? "missing" : "insecure");
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment", width: { ideal: 1280 } }, audio: false });
      } catch (e) {
        if (!stopped) setState(e instanceof DOMException && e.name === "NotAllowedError" ? "denied" : "missing");
        return;
      }
      if (stopped || !video.current) return stream.getTracks().forEach((t) => t.stop());
      video.current.srcObject = stream;
      await video.current.play().catch(() => undefined);
      setState("on");
      const read = await makeReader();
      const look = async () => {
        if (stopped || !video.current) return;
        const code = (await read(video.current).catch(() => null))?.trim();
        if (stopped) return;
        if (code && (code !== last.code || Date.now() - last.at > SAME_CODE_MS)) {
          navigator.vibrate?.(60);
          report.current(code);
        }
        if (code) last = { code, at: Date.now() };
        timer = setTimeout(look, LOOK_EVERY_MS);
      };
      look();
    }
    start();
    return () => {
      stopped = true;
      clearTimeout(timer);
      stream?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  const problem = state === "denied" || state === "missing" || state === "insecure" ? w(state) : "";
  return (
    <div>
      {problem ? <p role="alert" className="rounded-2xl bg-raised p-4 text-[15px] leading-5">{problem}</p> : (
        <div className="relative aspect-square w-full overflow-hidden rounded-2xl bg-black">
          <video ref={video} muted playsInline className="size-full object-cover" aria-label={w("aim")} />
          <div className="pointer-events-none absolute inset-[14%] rounded-3xl border-[3px] border-white/85" aria-hidden />
          <p className="absolute inset-x-0 bottom-0 bg-black/65 px-3 pb-2 pt-2.5 text-center text-[15px] leading-5" role="status">{state === "starting" ? w("starting") : w("aim")}</p>
        </div>
      )}
      <Button variant="ghost" className="mt-3 w-full" onClick={onClose}>{w("stop")}</Button>
    </div>
  );
}
