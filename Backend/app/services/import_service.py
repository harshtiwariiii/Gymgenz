"""Bringing members over from Excel, a CSV file or another app.

The owner pastes the cells (or picks the file), sees what each row will become, and then
saves. Good rows are saved together; rows with a problem or an already known mobile number
are left out and listed, so the same file can be fixed and sent again without doubles.
"""

import csv
import io
import re
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.core.saas import effective_tier
from app.core.timeutils import add_months, gym_today
from app.models import new_id
from app.repositories.domain import MemberRepository
from app.services import audit
from app.services.billing import issue_invoice, money
from app.services.locks import lock_gym
from app.services.messaging import normalize_indian_mobile

MAX_ROWS = 1000
COLUMNS = {
    "name": ("name", "membername", "fullname", "member", "customername", "नाम"),
    "mobile": ("mobile", "mobileno", "mobilenumber", "phone", "phoneno", "phonenumber", "contact", "contactno", "contactnumber", "whatsapp", "whatsappnumber", "मोबाइल", "फोन"),
    "email": ("email", "emailid", "emailaddress", "mail"),
    "address": ("address", "पता"),
    "join_date": ("joindate", "joiningdate", "dateofjoining", "doj", "joined", "joinedon", "admissiondate"),
    "plan": ("plan", "planname", "package", "membership", "membershipplan", "membershiptype", "प्लान"),
    "expiry": ("expiry", "expirydate", "expireson", "enddate", "endson", "ends", "validtill", "validupto", "planexpiry"),
    "status": ("status", "memberstatus"),
    "due": ("due", "dues", "dueamount", "balance", "balanceamount", "pending", "pendingamount", "बाकी"),
}
# Day first, as dates are written in India; 2026-12-31 is read too.
DATE_FORMATS = ("%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y-%m-%d", "%d/%m/%y", "%d-%m-%y", "%d.%m.%y", "%d %b %Y", "%d-%b-%Y", "%d-%b-%y", "%d %B %Y")
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


class RowError(ValueError):
    pass


def _bad(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=detail)


def _key(header: str) -> str:
    return re.sub(r"[\W_]+", "", header.strip().lower().lstrip("\ufeff"))


def parse_day(value: str, what: str) -> date | None:
    value = value.strip()
    if not value:
        return None
    value = re.sub(r"[ T]\d{1,2}:\d{2}(:\d{2})?$", "", value)  # Excel adds 00:00:00
    for fmt in DATE_FORMATS:
        try:
            day = datetime.strptime(value, fmt).date()
        except ValueError:
            continue
        if 1990 <= day.year <= 2100:
            return day
    raise RowError(f"Can't read the {what} \"{value[:20]}\". Write it like 31/12/2026.")


def parse_mobile(value: str) -> str:
    if re.search(r"\d[eE]\+?\d", value):
        raise RowError("Excel shortened this mobile number. Set the column to Text or Number without decimals, then copy again.")
    digits = re.sub(r"\D", "", re.sub(r"\.0+$", "", value.strip()))
    number = normalize_indian_mobile(digits)
    if not number or len(number) != 12 or not number.startswith("91"):
        raise RowError("The mobile number needs 10 digits")
    return number[2:]


def parse_due(value: str) -> Decimal | None:
    cleaned = re.sub(r"(?i)rs\.?|inr|₹|,|\s|/-", "", value)
    if cleaned in ("", "-"):
        return None
    try:
        amount = money(Decimal(cleaned))
    except InvalidOperation:
        raise RowError(f"Can't read the due amount \"{value[:20]}\"") from None
    if not amount.is_finite():  # "nan", as some exports write an empty cell
        raise RowError(f"Can't read the due amount \"{value[:20]}\"")
    if not 0 <= amount <= 10_000_000:
        raise RowError("The due amount can't be negative or this large")
    return amount or None


class ImportService:
    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def _table(text: str) -> tuple[dict[str, int], list[str], list[tuple[int, list[str]]]]:
        """Which column holds what, the columns not used, and the rows with their line number."""
        head = next((line for line in text.splitlines() if line.strip()), "")
        delimiter = max("\t,;", key=head.count)  # cells copied from Excel are separated by tabs
        try:
            rows = [(i, [c.strip() for c in row]) for i, row in enumerate(csv.reader(io.StringIO(text), delimiter=delimiter), start=1) if any(c.strip() for c in row)]
        except csv.Error:
            raise _bad("This doesn't look like a table. Save the sheet as CSV, or copy the cells and paste them.") from None
        if not rows:
            raise _bad("There is nothing to read")
        found, ignored = {}, []
        for i, header in enumerate(rows[0][1]):
            field = next((f for f, names in COLUMNS.items() if _key(header) in names and f not in found), None)
            if field:
                found[field] = i
            elif header:
                ignored.append(header[:40])
        if "name" not in found or "mobile" not in found:
            raise _bad("The first row must have the column names, with at least Name and Mobile")
        if len(rows) - 1 > MAX_ROWS:
            raise _bad(f"At most {MAX_ROWS} members at a time. Split the sheet into parts.")
        return found, ignored, rows[1:]

    def run(self, gym: models.Gym, data: dict, actor: models.User) -> dict:
        found, ignored, rows = self._table(data["text"])
        today = gym_today(gym.timezone)
        plans = list(self.db.scalars(select(models.MembershipPlan).where(models.MembershipPlan.gym_id == gym.id)))
        by_name = {p.name.lower(): p for p in plans}
        default = next((p for p in plans if p.id == data["default_plan_id"]), None)
        if data["default_plan_id"] and not default:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan not found")
        lock_gym(self.db, gym.id)
        known = {normalize_indian_mobile(m) for m in self.db.scalars(select(models.Member.mobile_number).where(models.Member.gym_id == gym.id, models.Member.erased_at.is_(None)))}
        out, good = [], []
        for line, cells in rows:
            cell = {f: cells[i] if i < len(cells) else "" for f, i in found.items()}
            row = {"line": line, "name": cell["name"][:140], "mobile_number": cell["mobile"][:30], "plan": cell.get("plan") or None,
                   "expiry_date": None, "due": None, "status": "ok", "message": None}
            try:
                parsed = self._row(cell, by_name, default, today)
                row |= {"mobile_number": parsed["mobile"], "plan": parsed["plan"].name if parsed["plan"] else None, "expiry_date": parsed["expiry"], "due": parsed["due"]}
                if "91" + parsed["mobile"] in known:
                    row |= {"status": "duplicate", "message": "This mobile number is already a member"}
                else:
                    known.add("91" + parsed["mobile"])
                    good.append(parsed)
            except RowError as problem:
                row |= {"status": "error", "message": str(problem)}
            out.append(row)
        tier = effective_tier(gym, today)
        if tier.member_limit is not None and MemberRepository(self.db).count(gym.id) + len(good) > tier.member_limit:
            raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=f"The {tier.name} plan allows {tier.member_limit} members. Upgrade to add these.")
        save = not data["dry_run"] and bool(good)
        if save:
            for parsed in good:
                self._save(gym, parsed, data["whatsapp_consent"], today)
            audit.record(self.db, gym.id, actor, "member.import", "gym", gym.id, f"{len(good)} {'member' if len(good) == 1 else 'members'}")
            self.db.commit()
        else:
            self.db.rollback()  # only the lock
        count = {s: sum(1 for r in out if r["status"] == s) for s in ("ok", "duplicate", "error")}
        return {"columns": list(found), "ignored_columns": ignored, "rows": out, "ok": count["ok"], "duplicates": count["duplicate"], "errors": count["error"], "saved": save}

    @staticmethod
    def _row(cell: dict, by_name: dict, default: models.MembershipPlan | None, today: date) -> dict:
        if cell.get("status", "").lower() == "archived":
            raise RowError("This person was archived in the old list, so they are left out")
        name = " ".join(cell["name"].split())
        if not name:
            raise RowError("The name is empty")
        if len(name) > 140:
            raise RowError("The name is too long")
        mobile = parse_mobile(cell["mobile"])
        email = (cell.get("email") or "").lower() or None
        if email and (not EMAIL.fullmatch(email) or len(email) > 180):
            raise RowError(f"Can't read the email \"{email[:40]}\"")
        joined = parse_day(cell.get("join_date", ""), "join date")
        if joined and joined > today:
            raise RowError("The join date is in the future")
        expiry = parse_day(cell.get("expiry", ""), "end date")
        plan = None
        if expiry:
            wanted = cell.get("plan", "")
            plan = by_name.get(wanted.lower()) if wanted else default
            if not plan:
                raise RowError(f"No plan called \"{wanted[:40]}\". Add it in Memberships, or correct the name." if wanted else "Pick which plan to use for rows without one")
        return {"name": name, "mobile": mobile, "email": email, "address": cell.get("address") or None, "joined": joined, "expiry": expiry,
                "plan": plan, "due": parse_due(cell.get("due", "")), "status": "inactive" if cell.get("status", "").lower() == "inactive" else "active"}

    def _save(self, gym: models.Gym, row: dict, consent: bool, today: date) -> None:
        start = add_months(row["expiry"] + timedelta(days=1), -row["plan"].duration_months) if row["expiry"] else None
        member = models.Member(
            id=new_id(), gym_id=gym.id, name=row["name"], mobile_number=row["mobile"], email=row["email"], address=row["address"],
            join_date=row["joined"] or min(start or today, today), status=row["status"], whatsapp_consent=consent)
        self.db.add(member)
        self.db.flush()
        if row["expiry"]:
            self.db.add(models.Membership(
                gym_id=gym.id, member_id=member.id, plan_id=row["plan"].id, start_date=start, expiry_date=row["expiry"],
                status="active" if row["expiry"] >= today else "expired"))
        if row["due"]:
            issue_invoice(self.db, gym, member.id, None, row["due"], today, "Balance from before GymFlow", old_balance=True)
