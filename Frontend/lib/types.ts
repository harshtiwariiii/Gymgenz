export type DashboardSummary = {
  total_members: number;
  active_members: number;
  expiring_memberships: number;
  revenue: number;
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
  status: string;
  qr_token: string;
};

export type Payment = {
  id: string;
  member_id: string;
  amount: number;
  paid_amount: number;
  due_amount: number;
  payment_date: string;
  payment_method: string;
};

export type Notification = {
  id: string;
  notification_type: string;
  title: string;
  message: string;
  channel: string;
  status: string;
};
