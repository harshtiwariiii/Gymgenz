# ADR 0009: Personal training: typed logging, body history and coaching insights

**Status:** accepted, 2026-12-13

**Context.** Members (and the owner, training at their own gym) want to see how much stronger they get over weeks and months, for every muscle, plus how their body weight and measurements change. Picking a muscle, an exercise and five numbers for every set is too slow between sets. Body weight was a single value on the member, so a pull-up logged for last week used today's weight, and there was no weight history at all.

**Decision.**
- **Body history.** New `body_logs` table: one row per member per day with weight and tape measurements (waist, chest, arm, thigh), any of them optional. `members.body_weight_kg` stays as the latest weigh-in, kept in step on every save and delete. The migration turns each existing body weight into the member's first log. The member form and `PUT /strength/body-weight` both write a log. Members also get a weight goal (gain, lose, maintain) and an optional target weight.
- **Bodyweight moves use the weight of their day.** Pull-ups, dips and push-ups take the latest weigh-in on or before the set's date. Changing or deleting a weigh-in re-scores the bodyweight sets from that day on.
- **Typed logging.** `POST /strength/quick-log` reads lines such as `bench 60x8x3`, `squat 100 5x5`, `bench 60x8,8,7`, `pullup +10x8`, `135lb x5`, `bw 72.5`, `waist 81` and date lines (`yesterday`, `12/12`, `mon`). Exercise names match the gym's list, the shared list, common short names (bp, ohp, rdl, dl) and close spellings. `dry_run` (the default) previews each line with the last session, the next target and any new record; saving is all or nothing. `GET /strength/quick-log/last` returns the latest workout as text, to repeat it.
- **Insights.** `GET /strength/insights` works out personal records (best e1RM, heaviest load, gain since the first session, strength relative to body weight), hard sets per muscle per week against a 10 to 20 target (helpers count half), push/pull and quad/hamstring balance, a 26-week training calendar, the streak, muscles with no direct work for 14 days, plateaus (no new best in the last 3 trained weeks), a month-by-month summary and coach's notes. Next-time targets follow double progression: one more rep up to about 12, then the smallest jump (2.5 kg upper body, 5 kg lower body); sets of 5 or fewer go up in weight straight away.
- **Body summary.** `GET /strength/body` gives the 7-day average, 7 and 30-day change, the weekly rate (least-squares slope over 28 days, needing 3 weigh-ins over a week or more), pace advice for the goal (lean gain 0.1 to 0.5% a week, fat loss 0.25 to 1%), weeks to target, measurement changes, and protein per kg from the food log (1.6 to 2.2 g/kg).
- `/strength/progress` accepts up to 520 weeks; long ranges start at the first workout.
- The Strength page has four tabs (Log, Progress, Records, Body). Charts are inline SVG built to the data-viz rules: one axis, a crosshair tooltip that arrow keys also drive, a table or list with the same numbers, and colours checked with the validator on the card colour.

**Consequences.**
- Insights read every set the member has logged, selecting only the columns they need. That is fine for years of training (tens of thousands of rows). If it ever gets slow, cache by member and last set time.
- The typed grammar is documented in the app ("How to type it") and in `services/quicklog.py`. A plain `AxB` on a bodyweight exercise means sets × reps, so added weight needs a `+`.
- Erasure deletes body logs and the goal; the data export includes them.
