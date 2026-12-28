// Money and other decimals arrive as strings (exact Decimal on the server). Use num() to do maths.
export type Dec = string;
export const num = (v: Dec | number | null | undefined) => Number(v ?? 0);
export const inr = (v: Dec | number | null | undefined) => `${num(v) < 0 ? "-" : ""}₹${Math.abs(num(v)).toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;

export type Role = "super_admin" | "gym_owner" | "receptionist" | "trainer" | "member";

export type GymBrief = { id: string; name: string; timezone: string; language: "en" | "hi"; subscription_tier: string };

export type User = {
  id: string;
  gym_id: string | null;
  name: string;
  email: string;
  is_active: boolean;
  role: { id: string; name: Role };
  gym: GymBrief | null;
  /** The person's own language; null follows the gym. */
  language: "en" | "hi" | null;
  /** Current photo id (also its version in image URLs); null = no photo. */
  photo_id: string | null;
  /** The member record this login trains as (members, and staff who train here too). */
  member_id: string | null;
};

export type Gym = GymBrief & {
  owner_name: string;
  email: string;
  mobile: string;
  address: string | null;
  city: string | null;
  status: string;
  upi_id: string | null;
  subscription_valid_until: string | null;
  gstin: string | null;
  gst_rate: Dec;
  prices_include_gst: boolean;
  block_expired_checkin: boolean;
  join_enabled: boolean;
};
export type StaffUser = User;
export type GymStats = Gym & { member_count: number; active_memberships: number; created_at: string | null };
export type Tier = { code: string; name: string; price_inr_per_month: number; member_limit: number | null; staff_limit: number | null; features: string[] };
export type Subscription = {
  tier: string;
  tier_name: string;
  effective_tier: string;
  valid_until: string | null;
  days_left: number | null;
  member_count: number;
  member_limit: number | null;
  staff_count: number;
  staff_limit: number | null;
  features: string[];
  pay_links: Record<string, string>;
  /** False during the pilot: every feature on, no limits, no plans or prices shown. */
  pricing_enabled: boolean;
};
export type AppMeta = { api_version: string; min_app_version: string; latest_app_version: string; platform_name: string; pricing_enabled: boolean; signup_enabled: boolean };
export type SubscriptionPayment = { id: string; gym_id: string; tier: string; months: number; amount: Dec; paid_on: string; reference: string | null; valid_until: string; credit_days: number };
export type AuditEntry = { id: string; action: string; entity_type: string; entity_id: string | null; detail: string | null; actor_name: string | null; created_at: string | null };

export type DashboardSummary = {
  total_members: number;
  active_members: number;
  expiring_memberships: number;
  /** null for trainers. */
  revenue: Dec | null;
  revenue_this_month: Dec | null;
  dues_outstanding: Dec | null;
  todays_attendance: number;
  inactive_members: number;
};

export type Member = {
  id: string;
  gym_id: string;
  name: string;
  mobile_number: string;
  email?: string | null;
  address?: string | null;
  emergency_contact?: string | null;
  join_date: string;
  status: "active" | "inactive" | "archived";
  qr_token: string;
  whatsapp_consent: boolean;
  daily_kcal_target: number | null;
  body_weight_kg: Dec | null;
  has_login: boolean;
  login_active: boolean | null;
  /** A staff login (owner, trainer, receptionist) that trains here too. */
  staff_login: boolean;
  login_role: Role | null;
  photo_id: string | null;
  erasure_requested_at: string | null;
  erased_at: string | null;
};

export type Plan = { id: string; name: string; duration_months: number; price: Dec; is_active: boolean };
export type Membership = {
  id: string;
  member_id: string;
  plan_id: string;
  start_date: string;
  expiry_date: string;
  status: "active" | "expired" | "cancelled";
  member_name: string;
  plan_name: string;
  days_left: number;
  frozen_from: string | null;
  frozen_until: string | null;
  cancelled_on: string | null;
  cancel_reason: string | null;
};

export type CheckInResult = { id: string; member_id: string; member_photo_id: string | null; check_in_time: string; member_name: string; membership_status: "active" | "expired" | "none" | "frozen" | "not_started"; expiry_date: string | null };
export type Attendance = { id: string; member_id: string; member_name?: string | null; member_photo_id?: string | null; check_in_time: string; check_out_time: string | null; duration_minutes: number | null; source_type: string; auto_closed: boolean };

export type Payment = {
  id: string;
  member_id: string;
  invoice_id: string | null;
  settles_payment_id: string | null;
  amount: Dec;
  paid_amount: Dec;
  due_amount: Dec;
  payment_date: string;
  payment_method: string;
  reference: string | null;
  note: string | null;
  status: "ok" | "void";
  void_reason: string | null;
  refunded: boolean;
  voided_at: string | null;
  member_name: string;
};

export type Invoice = {
  id: string;
  member_id: string;
  membership_id: string | null;
  invoice_number: string;
  issued_on: string | null;
  amount: Dec;
  due_amount: Dec;
  status: "pending" | "partial" | "paid" | "void" | "cancelled" | "written_off";
  member_name: string;
  gst_rate: Dec | null;
  taxable_amount: Dec | null;
  tax_amount: Dec | null;
  description: string | null;
};
export type InvoiceParty = { name: string; address: string | null; city?: string | null; mobile?: string | null; mobile_number?: string | null; email?: string | null; gstin?: string | null };
export type InvoiceDetail = Invoice & { gym: InvoiceParty; member: InvoiceParty; line: string; sac: string; cgst: Dec | null; sgst: Dec | null; payments: Payment[] };
export type Lead = { id: string; name: string; gym_name: string; city: string; phone: string; email: string | null; members: number | null; message: string | null; status: "new" | "contacted" | "won" | "lost"; created_at: string };
export type MyNotification = { id: string; notification_type: string; title: string; message: string; created_at: string | null; read_at: string | null };

export type Notification = {
  id: string;
  member_id: string | null;
  notification_type: string;
  title: string;
  message: string;
  channel: string;
  status: string;
  created_at: string | null;
  whatsapp_link: string | null;
};

export type MembershipState = CheckInResult["membership_status"];
export type HomeStrength = { exercise_id: string; exercise_name: string; latest_e1rm_kg: Dec; change_kg: Dec | null; steady: boolean; points: { week_start: string; best_e1rm_kg: Dec }[] };
export type MyHome = {
  today: string;
  checked_in_at: string | null;
  visits: { total_days: number; week_days: string[]; days_target: number | null; streak_weeks: number; days_this_month: number };
  membership_state: MembershipState;
  weight: { weight_kg: Dec | null; logged_on: string | null; next_on: string };
  strength: HomeStrength | null;
  food: { target_kcal: number | null; eaten_kcal: Dec };
};
export type MyProfile = { member: Member; gym: GymBrief; membership: Membership | null };

export type Meal = "breakfast" | "lunch" | "dinner" | "snack";
export type Food = {
  id: string;
  gym_id: string | null;
  name: string;
  name_hi: string | null;
  category: string;
  kcal_per_100g: Dec;
  protein_per_100g: Dec;
  carbs_per_100g: Dec;
  fat_per_100g: Dec;
  serving_name: string;
  serving_grams: Dec;
};
export type Totals = { kcal: Dec; protein_g: Dec; carbs_g: Dec; fat_g: Dec };
export type FoodLog = Totals & { id: string; member_id: string; food_id: string; food_name: string; food_name_hi: string | null; serving_name: string; serving_grams: Dec; log_date: string; meal: Meal; grams: Dec; extra_oil_tsp: Dec };
export type NutritionDay = { member_id: string; log_date: string; target_kcal: number | null; totals: Totals; by_meal: Record<Meal, Totals>; entries: FoodLog[] };
export type TrendDay = { log_date: string; kcal: Dec; protein_g: Dec };

/** gym_id empty = shared catalogue; member_id set = that member's own exercise. */
export type Exercise = { id: string; gym_id: string | null; member_id: string | null; name: string; name_hi: string | null; primary_muscle: string; secondary_muscles: string[]; equipment: string };
/** GET /strength/exercises/{id}/last: the last day before today, and the best before today (null the first time). */
export type ExerciseLastTime = { performed_on: string | null; sets: { weight_kg: Dec; reps: number }[]; best_e1rm_kg: Dec | null };
export type WorkoutSet = { id: string; exercise_id: string; exercise_name: string; primary_muscle: string; performed_on: string; weight_kg: Dec; load_kg: Dec | null; reps: number; reps_left: number | null; e1rm_kg: Dec };
export type ExerciseWeek = { week_start: string; best_e1rm_kg: Dec; top_weight_kg: Dec; volume_kg: Dec; sets: number; change_kg: Dec | null; change_pct: Dec | null };
export type ExerciseProgress = {
  exercise_id: string;
  exercise_name: string;
  primary_muscle: string;
  weeks: ExerciseWeek[];
  first_e1rm_kg: Dec;
  latest_e1rm_kg: Dec;
  avg_weekly_gain_kg: Dec | null;
  avg_weekly_gain_pct: Dec | null;
};
export type MuscleProgress = { muscle: string; exercises: number; assisting_exercises: number; weeks: { week_start: string; volume_kg: Dec; sets: number; avg_change_pct: Dec | null }[]; avg_weekly_gain_pct: Dec | null };
export type StrengthProgress = { member_id: string; body_weight_kg: Dec | null; from_week: string; to_week: string; exercises: ExerciseProgress[]; muscles: MuscleProgress[] };

// --- Personal training: body log, quick log, insights ---------------------------
export type WeightGoal = "gain" | "lose" | "maintain";
export type BodyLog = { id: string; member_id: string; logged_on: string; weight_kg: Dec | null; waist_cm: Dec | null; chest_cm: Dec | null; arm_cm: Dec | null; thigh_cm: Dec | null };
export type MeasurementField = "waist_cm" | "chest_cm" | "arm_cm" | "thigh_cm";
export type BodySummary = {
  member_id: string;
  goal: WeightGoal | null;
  target_weight_kg: Dec | null;
  latest_weight_kg: Dec | null;
  latest_on: string | null;
  avg7_kg: Dec | null;
  change_7d_kg: Dec | null;
  change_30d_kg: Dec | null;
  weekly_rate_kg: Dec | null;
  weekly_rate_pct: Dec | null;
  pace: "good" | "warn" | "info";
  advice: string;
  weeks_to_target: number | null;
  protein_g_per_day: Dec | null;
  protein_days: number;
  protein_g_per_kg: Dec | null;
  protein_advice: string | null;
  points: { logged_on: string; weight_kg: Dec; avg7_kg: Dec }[];
  measurements: { field: MeasurementField; latest: Dec; latest_on: string; first: Dec; first_on: string; change: Dec }[];
  entries: BodyLog[];
};
export type QuickLine = {
  line_no: number;
  text: string;
  kind: "sets" | "body" | "date" | "error";
  performed_on: string;
  exercise_id: string | null;
  exercise_name: string | null;
  primary_muscle: string | null;
  sets: { weight_kg: Dec; reps: number; load_kg: Dec; e1rm_kg: Dec }[];
  body: Partial<Record<"weight_kg" | MeasurementField, Dec>> | null;
  note: string | null;
  error: string | null;
  last: string | null;
  next: string | null;
  new_pr: boolean;
};
export type QuickLogResult = { lines: QuickLine[]; saved: boolean; sets_saved: number; body_saved: number; errors: number; new_prs: string[] };
export type NextHint = { weight_kg: Dec; reps: number; text: string; alt: string | null };
export type PersonalRecord = {
  exercise_id: string;
  exercise_name: string;
  primary_muscle: string;
  equipment: string;
  best_e1rm_kg: Dec;
  best_on: string;
  best_set: string;
  heaviest_kg: Dec;
  heaviest_reps: number;
  heaviest_on: string;
  first_e1rm_kg: Dec;
  first_on: string;
  gain_pct: Dec | null;
  sessions: number;
  last_on: string;
  last_sets: string;
  next: NextHint | null;
  new_pr: boolean;
  plateau: boolean;
  relative_to_bw: Dec | null;
  level: string | null;
  next_level: string | null;
  next_level_kg: Dec | null;
};
export type MuscleSets = { muscle: string; weeks: { week_start: string; sets: Dec }[]; this_week: Dec; avg_4w: Dec | null; status: "low" | "good" | "high" | null };
export type Tone = "good" | "warn" | "info";
export type TrainingProfile = { experience: string | null; sex: string | null; age: number | null; height_cm: number | null; training_days_per_week: number | null; weight_goal: string | null };
export type StrengthInsights = {
  member_id: string;
  body_weight_kg: Dec | null;
  records: PersonalRecord[];
  muscle_sets: MuscleSets[];
  target_sets: [number, number];
  balance: { name: "push_pull" | "quad_ham"; a: number; b: number; ratio: Dec | null; tone: Tone; text: string }[];
  calendar: { day: string; sets: number }[];
  calendar_from: string;
  streak_weeks: number;
  days_target: number | null;
  profile: TrainingProfile | null;
  days_this_week: number;
  avg_days_per_week: Dec;
  last_trained: string | null;
  neglected: { muscle: string; last_on: string | null; days_ago: number | null }[];
  monthly: { month: string; training_days: number; sets: number; volume_kg: Dec; prs: number }[];
  tips: { kind: string; tone: Tone; text: string }[];
};

// --- My account ---------------------------------------------------------------
export type Sex = "female" | "male";
export type Experience = "beginner" | "intermediate" | "advanced";
export type AccountMember = {
  id: string;
  name: string;
  mobile_number: string;
  email: string | null;
  address: string | null;
  emergency_contact: string | null;
  whatsapp_consent: boolean;
  join_date: string;
  status: string;
  body_weight_kg: Dec | null;
  weight_goal: WeightGoal | null;
  target_weight_kg: Dec | null;
  daily_kcal_target: number | null;
  height_cm: number | null;
  birth_year: number | null;
  sex: Sex | null;
  experience: Experience | null;
  training_days_per_week: number | null;
};
export type SuggestedTargets = {
  kcal: number | null;
  resting_kcal: number | null;
  maintenance_kcal: number | null;
  protein_g: number | null;
  protein_low_g: number | null;
  protein_high_g: number | null;
  missing: ("weight" | "height" | "birth_year")[];
  basis: string | null;
};
export type Account = { user: User; member: AccountMember | null; can_train_here: boolean; suggested: SuggestedTargets | null };
export type DeviceSession = { id: string; device: string; last_active: string; expires_at: string; current: boolean };

// Staff attendance -----------------------------------------------------------------
export type StaffShift = { id: string; user_id: string; day: string; started_at: string; ended_at: string | null; minutes: number | null; missed_out: boolean; source: "self" | "owner" };
export type StaffMonth = { user_id: string; name: string; role: Role; photo_id: string | null; is_active: boolean; days: number; minutes: number; shifts: number; missed_outs: number; open_shift: StaffShift | null };
export type StaffBoard = { month: string; today: string; staff: StaffMonth[] };
export type MyShifts = { month: string; today: string; open_shift: StaffShift | null; minutes_today: number; days: number; minutes: number; missed_outs: number; shifts: StaffShift[] };

// Joining form ---------------------------------------------------------------------
export type JoinForm = { gym_name: string; city: string | null; language: "en" | "hi"; plans: { id: string; name: string; duration_months: number; price: Dec }[] };
export type JoinRequest = {
  id: string; name: string; mobile_number: string; address: string | null; emergency_contact: string | null; weight_goal: "gain" | "lose" | "maintain" | null;
  plan_id: string | null; whatsapp_consent: boolean; email: string | null; created_at: string;
  existing_member_id: string | null; existing_member_name: string | null; email_taken: boolean;
};
export type JoinSettings = { enabled: boolean; code: string | null; url: string | null; pending: number };
export type JoinApproved = { member: Member; login_created: boolean; invoice_id: string | null; due_amount: Dec | null };

// Paying from the member app -------------------------------------------------------
export type Claim = { id: string; invoice_id: string | null; plan_id: string | null; what: string; amount: Dec; reference: string; paid_on: string; status: "pending" | "confirmed" | "rejected"; reject_reason: string | null; created_at: string | null };
export type DeskClaim = Claim & { member_id: string; member_name: string; mobile_number: string };
export type MyBilling = {
  can_pay: boolean; due: Dec;
  invoices: { id: string; invoice_number: string; issued_on: string | null; description: string | null; amount: Dec; due_amount: Dec }[];
  plans: { id: string; name: string; duration_months: number; amount: Dec; starts_on: string }[];
  claims: Claim[];
};
export type PayLink = { upi_uri: string; qr_svg: string; amount: Dec; payee: string; upi_id: string };
export type Receipt = { message: string; whatsapp_link: string | null };

// Today and money --------------------------------------------------------------------
export type TodayReason = { kind: "ended" | "ending" | "due" | "missing"; on: string | null; amount: Dec | null };
export type TodayPerson = { member_id: string; name: string; mobile_number: string; photo_id: string | null; reasons: TodayReason[]; whatsapp_link: string | null };
export type TodayBoard = { today: string; people: TodayPerson[]; people_total: number; join_requests: number; payment_claims: number; on_duty: { user_id: string; name: string; role: Role; since: string }[] };
export type DayMoney = { day: string; today: string; total: Dec; by_method: Record<string, Dec>; payments: number; voided: number; refunded: Dec };
export type MoneyReport = { months: { month: string; total: Dec; by_method: Record<string, Dec>; joined: number }[]; plans: { plan_id: string; name: string; active_members: number; sold_90_days: number }[] };

export type ImportResult = {
  columns: string[]; ignored_columns: string[]; ok: number; duplicates: number; errors: number; saved: boolean;
  rows: { line: number; name: string; mobile_number: string; plan: string | null; expiry_date: string | null; due: Dec | null; status: "ok" | "duplicate" | "error"; message: string | null }[];
};
