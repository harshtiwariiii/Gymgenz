"use client";

import { useEffect, useId, useRef, useState } from "react";
import { useI18n } from "@/lib/i18n";
import { useDialog } from "@/lib/use-dialog";
import { errorText } from "@/components/ui";

/** The member's QR code for the front desk's scanner. Only the desk checks people in. */
export function CheckInSheet({ qr, qrError, name, plan, warning, onNewCode, onRetry, onClose }: {
  qr: string;
  qrError: string;
  name: string;
  plan: string;
  /** The plan isn't active: said here too, before the desk does. */
  warning: string;
  /** false: the new code is made, but its picture didn't load (`qrError` says why). */
  onNewCode: () => Promise<boolean>;
  onRetry: () => void;
  onClose: () => void;
}) {
  const { t } = useI18n();
  const titleId = useId();
  const sheet = useRef<HTMLElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  useDialog(sheet, onClose);
  useEffect(() => closeButton.current?.focus({ preventScroll: true }), []);

  async function newCode() {
    if (busy) return;
    setBusy(true);
    setNote("");
    try {
      if (await onNewCode()) setNote(t("home.newCodeDone"));
    } catch (e) {
      setNote(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 bg-black/70" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <section
        ref={sheet}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className="absolute inset-x-0 bottom-0 mx-auto flex max-h-[94dvh] w-full max-w-[480px] animate-sheet-up flex-col items-center overflow-y-auto rounded-t-[28px] bg-smoke px-[22px] pb-[max(24px,env(safe-area-inset-bottom))] pt-5 text-center motion-reduce:animate-none"
      >
        <div className="flex w-full items-center justify-between gap-3">
          <h2 id={titleId} className="m-0 text-[26px] font-extrabold leading-[34px] tracking-[-0.6px]" style={{ fontStretch: "112%" }}>{t("home.checkIn")}</h2>
          <button ref={closeButton} type="button" onClick={onClose} className="touch-grow h-11 flex-none !rounded-[22px] bg-key px-4 text-base font-semibold">{t("log.close")}</button>
        </div>
        <p className="mb-4 mt-1.5 w-full text-left text-[17px] leading-6 text-soft">{t("home.showDesk")}</p>
        {warning ? <p className="mb-4 w-full rounded-2xl bg-key px-4 pb-2.5 pt-3 text-left text-base font-semibold leading-5">{warning}</p> : null}
        {qr ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={qr} alt={t("home.codeAlt")} className="aspect-square w-full max-w-[264px] rounded-3xl bg-white p-5" />
        ) : qrError ? (
          <div className="flex aspect-square w-full max-w-[264px] flex-col items-center justify-center gap-3 rounded-3xl bg-key p-5">
            <p role="alert" className="text-[15px] leading-5">{qrError}</p>
            <button type="button" onClick={onRetry} className="touch-grow h-11 !rounded-[22px] bg-white px-4 font-bold text-ember-ink">{t("home.retry")}</button>
          </div>
        ) : (
          <div className="aspect-square w-full max-w-[264px] animate-pulse rounded-3xl bg-key motion-reduce:animate-none" />
        )}
        <strong className="mt-4 text-[22px] font-extrabold leading-7">{name}</strong>
        <span className="text-[15px] leading-6 text-soft">{plan}</span>
        <button type="button" onClick={newCode} aria-busy={busy} className="touch-grow mt-3 h-11 !rounded-[22px] bg-key px-4 text-[15px] font-semibold">{t("home.newCode")}</button>
        <p role="status" className="min-h-6 pt-2 text-[15px] leading-5 text-soft">{note}</p>
      </section>
    </div>
  );
}
