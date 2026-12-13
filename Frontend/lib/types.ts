// Money and other decimals arrive as strings (exact Decimal on the server). Use num() to do maths.
export type Dec = string;
export const num = (v: Dec | number | null | undefined) => Number(v ?? 0);
export const inr = (v: Dec | number | null | undefined) => `₹${num(v).toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;

export type Role = "super_admin" | "gym_owner" | "receptionist" | "trainer" | "member";

export type GymBrief = { id: string; name: string; timezone: string; language: "en" | "hi"; subscription_tier: string };

export type User = { id: string; gym_id: string | null; name: string; email: string; is_active: boolean; role: { id: string; name: Role }; gym: GymBrief | null };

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
  revenue: Dec;
  revenue_this_month: Dec;
  dues_outstanding: Dec;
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

export type CheckInResult = { id: string; member_id: string; check_in_time: string; member_name: string; membership_status: "active" | "expired" | "none" | "frozen" | "not_started"; expiry_date: string | null };
export type Attendance = { id: string; member_id: string; member_name?: string | null; check_in_time: string; check_out_time: string | null; duration_minutes: number | null; source_type: string; auto_closed: boolean };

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
};

export type Invoice = {
  id: string;
  member_id: string;
  membership_id: string | null;
  invoice_number: string;
  issued_on: string | null;
  amount: Dec;
  due_amount: Dec;
  status: "pending" | "partial" | "paid" | "void" | "cancelled";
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

export type Exercise = { id: string; gym_id: string | null; name: string; name_hi: string | null; primary_muscle: string; secondary_muscles: string[]; equipment: string };
export type WorkoutSet = { id: string; exercise_id: string; exercise_name: string; primary_muscle: string; performed_on: string; weight_kg: Dec; load_kg: Dec | null; reps: number; e1rm_kg: Dec };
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
