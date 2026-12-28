/** Indian numbers are often saved without the country code; WhatsApp needs it. */
export function whatsappUrl(mobile: string, text?: string): string {
  const digits = mobile.replace(/\D/g, "").replace(/^0(?=\d{10}$)/, "");
  return `https://wa.me/${digits.length === 10 ? `91${digits}` : digits}${text ? `?text=${encodeURIComponent(text)}` : ""}`;
}
export const telUrl = (mobile: string) => `tel:${mobile.replace(/[^\d+]/g, "")}`;
