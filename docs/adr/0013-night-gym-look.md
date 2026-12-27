# ADR 0013: One look for the whole app

**Status:** accepted, 2026-12-28. Replaces the black and volt-lime theme.

**Context.** The member home screen had the "Night gym" look (black, plate red, ember orange, Anek Latin) and every other screen had an older one, with small text and wide tables that scrolled sideways on phones.

**Decision.** The Night gym colours are the Tailwind tokens every screen uses. Red (`brand`) is only for the main action, ember only for the one thing to notice, yellow (`record`) only for "needs attention", green only for "fine". Lists of people and payments are rows whose buttons drop under the text on a phone, not tables. Buttons are at least 44 px high. Chart colours are checked for colour-blind readers against the card colour.

New screens keep their words next to the code with `useWords`, typed so that a missing Hindi word fails the build. The long training screens look their Hindi up by the English text (`lib/hindi.ts`); text without an entry stays in English.

Sentences the API writes (the coach's advice, refusals) are translated on the web side by matching them (`lib/api-hindi.ts`).

**Consequences.** A sentence reworded in the API shows in English until its entry is updated. The platform admin page and the printed GST invoice are in English only.
