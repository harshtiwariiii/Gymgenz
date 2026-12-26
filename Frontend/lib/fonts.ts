import { Anek_Devanagari } from "next/font/google";

/**
 * Anek Devanagari for the "Night gym" screens: one family for English and Hindi, with the
 * width axis for 112% headings. next/font downloads it at build time and serves it from
 * this site, as the CSP (font-src 'self') requires.
 */
export const anek = Anek_Devanagari({ subsets: ["latin", "devanagari"], axes: ["wdth"], display: "swap" });
