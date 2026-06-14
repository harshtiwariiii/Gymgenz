from __future__ import annotations

import os
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]


def write(path: str, content: str) -> None:
    target = ROOT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(textwrap.dedent(content).lstrip(), encoding="utf-8")


def write_binary(path: str, data: bytes) -> None:
    target = ROOT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def wrap(draw: ImageDraw.ImageDraw, text: str, max_width: int, fnt: ImageFont.ImageFont) -> list[str]:
    lines: list[str] = []
    for paragraph in text.splitlines():
        if not paragraph.strip():
            lines.append("")
            continue
        current = ""
        for word in paragraph.split():
            trial = f"{current} {word}".strip()
            if draw.textbbox((0, 0), trial, font=fnt)[2] <= max_width:
                current = trial
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
    return lines


def create_pdf(path: str, title: str, sections: list[tuple[str, str]]) -> None:
    pages: list[Image.Image] = []
    width, height = 1240, 1754
    margin = 110
    y = margin
    img = Image.new("RGB", (width, height), "#ffffff")
    draw = ImageDraw.Draw(img)
    title_font = font(38, True)
    h_font = font(24, True)
    body_font = font(19)
    small_font = font(15)

    def new_page() -> tuple[Image.Image, ImageDraw.ImageDraw, int]:
        page = Image.new("RGB", (width, height), "#ffffff")
        d = ImageDraw.Draw(page)
        d.rectangle((0, 0, width, 18), fill="#0f766e")
        d.text((margin, height - 70), "GymFlow - Smart Gym Management Platform", fill="#64748b", font=small_font)
        return page, d, margin

    img, draw, y = new_page()
    draw.text((margin, y), title, fill="#0f172a", font=title_font)
    y += 70
    draw.line((margin, y, width - margin, y), fill="#14b8a6", width=3)
    y += 40
    for heading, body in sections:
        if y > height - 260:
            pages.append(img)
            img, draw, y = new_page()
        draw.text((margin, y), heading, fill="#0f766e", font=h_font)
        y += 42
        for line in wrap(draw, body, width - 2 * margin, body_font):
            if y > height - 120:
                pages.append(img)
                img, draw, y = new_page()
            draw.text((margin, y), line, fill="#1e293b", font=body_font)
            y += 29 if line else 18
        y += 28
    pages.append(img)
    target = ROOT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    pages[0].save(target, "PDF", resolution=100, save_all=True, append_images=pages[1:])


def create_diagram_png(path: str, title: str, boxes: list[str], links: list[tuple[int, int]]) -> None:
    width, height = 1400, 900
    img = Image.new("RGB", (width, height), "#f8fafc")
    draw = ImageDraw.Draw(img)
    title_font = font(34, True)
    box_font = font(20, True)
    draw.text((70, 50), title, fill="#0f172a", font=title_font)
    coords: list[tuple[int, int, int, int]] = []
    cols = 3
    box_w, box_h = 340, 110
    x_gap, y_gap = 80, 90
    start_x, start_y = 90, 150
    for i, label in enumerate(boxes):
        row, col = divmod(i, cols)
        x1 = start_x + col * (box_w + x_gap)
        y1 = start_y + row * (box_h + y_gap)
        x2, y2 = x1 + box_w, y1 + box_h
        coords.append((x1, y1, x2, y2))
    for a, b in links:
        ax1, ay1, ax2, ay2 = coords[a]
        bx1, by1, bx2, by2 = coords[b]
        start = ((ax1 + ax2) // 2, ay2)
        end = ((bx1 + bx2) // 2, by1)
        draw.line((start, end), fill="#334155", width=3)
        draw.polygon([(end[0], end[1]), (end[0] - 8, end[1] - 14), (end[0] + 8, end[1] - 14)], fill="#334155")
    for idx, (x1, y1, x2, y2) in enumerate(coords):
        draw.rounded_rectangle((x1, y1, x2, y2), radius=16, fill="#ffffff", outline="#0f766e", width=3)
        for j, line in enumerate(wrap(draw, boxes[idx], box_w - 38, box_font)[:3]):
            draw.text((x1 + 22, y1 + 26 + j * 25), line, fill="#0f172a", font=box_font)
    target = ROOT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    img.save(target)


FILES = {
    ".gitignore": """
        .env
        .venv/
        __pycache__/
        *.pyc
        .pytest_cache/
        node_modules/
        .next/
        out/
        dist/
        .turbo/
        *.log
        .coverage
        htmlcov/
        Backend/gymflow.db
    """,
    ".env.example": """
        POSTGRES_DB=gymflow
        POSTGRES_USER=gymflow
        POSTGRES_PASSWORD=gymflow_password
        DATABASE_URL=postgresql+psycopg2://gymflow:gymflow_password@postgres:5432/gymflow
        JWT_SECRET_KEY=change-me-in-production
        ACCESS_TOKEN_EXPIRE_MINUTES=1440
        NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1
    """,
    "README.md": """
        # GymFlow - Smart Gym Management Platform

        GymFlow is a production-minded MVP for multi-tenant gym management. It includes a FastAPI backend, PostgreSQL schema, Next.js frontend, Docker Compose deployment, generated documentation, and architecture diagrams.

        ## Demo Credentials

        - Owner: `owner@gymflow.example.com` / `password123`
        - Receptionist: `reception@gymflow.example.com` / `password123`
        - Trainer: `trainer@gymflow.example.com` / `password123`
        - Member: `member@gymflow.example.com` / `password123`

        ## Local Backend

        ```bash
        cd Backend
        python -m venv .venv
        .venv\\Scripts\\activate
        pip install -r requirements.txt
        python -m app.seed
        uvicorn app.main:app --reload
        ```

        API docs are available at `http://localhost:8000/docs`.

        ## Local Frontend

        ```bash
        cd Frontend
        npm install
        npm run dev
        ```

        The app runs at `http://localhost:3000`.

        ## Docker

        ```bash
        docker compose up --build
        ```

        Services:
        - Frontend: `http://localhost:3000`
        - Backend: `http://localhost:8000`
        - PostgreSQL: `localhost:5432`

        ## Project Map

        - `Backend/`: FastAPI application with repository and service layers.
        - `Frontend/`: Next.js SaaS UI.
        - `Database/`: PostgreSQL schema, seed SQL, and migrations.
        - `Project-Documentation/`: Markdown sources and generated PDFs.
        - `Diagrams/`: Mermaid sources and PNG exports.
        - `Scripts/`: generation and operations scripts.
    """,
    "docker-compose.yml": """
        services:
          postgres:
            image: postgres:16-alpine
            environment:
              POSTGRES_DB: gymflow
              POSTGRES_USER: gymflow
              POSTGRES_PASSWORD: gymflow_password
            ports:
              - "5432:5432"
            volumes:
              - postgres_data:/var/lib/postgresql/data
              - ./Database/schema.sql:/docker-entrypoint-initdb.d/01_schema.sql:ro
              - ./Database/seed.sql:/docker-entrypoint-initdb.d/02_seed.sql:ro
            healthcheck:
              test: ["CMD-SHELL", "pg_isready -U gymflow -d gymflow"]
              interval: 5s
              timeout: 5s
              retries: 10

          backend:
            build:
              context: ./Backend
            environment:
              DATABASE_URL: postgresql+psycopg2://gymflow:gymflow_password@postgres:5432/gymflow
              JWT_SECRET_KEY: change-me-in-production
              ACCESS_TOKEN_EXPIRE_MINUTES: 1440
            ports:
              - "8000:8000"
            depends_on:
              postgres:
                condition: service_healthy

          frontend:
            build:
              context: ./Frontend
              args:
                NEXT_PUBLIC_API_BASE_URL: http://localhost:8000/api/v1
            environment:
              NEXT_PUBLIC_API_BASE_URL: http://localhost:8000/api/v1
            ports:
              - "3000:3000"
            depends_on:
              - backend

        volumes:
          postgres_data:
    """,
    "Backend/requirements.txt": """
        fastapi==0.115.5
        uvicorn[standard]==0.32.1
        SQLAlchemy==2.0.28
        psycopg2-binary==2.9.9
        PyJWT==2.10.1
        pydantic==1.10.24
        email-validator==2.2.0
        python-multipart==0.0.12
        pytest==8.3.4
        httpx==0.27.2
    """,
    "Backend/Dockerfile": """
        FROM python:3.11-slim

        WORKDIR /app
        ENV PYTHONDONTWRITEBYTECODE=1
        ENV PYTHONUNBUFFERED=1

        COPY requirements.txt .
        RUN pip install --no-cache-dir -r requirements.txt

        COPY app ./app
        EXPOSE 8000

        CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
    """,
    "Backend/pytest.ini": """
        [pytest]
        pythonpath = .
        testpaths = tests
    """,
    "Backend/app/__init__.py": "",
    "Backend/app/core/__init__.py": "",
    "Backend/app/core/config.py": """
        import os
        from functools import lru_cache


        class Settings:
            app_name = "GymFlow API"
            api_prefix = "/api/v1"
            database_url = os.getenv("DATABASE_URL", "sqlite:///./gymflow.db")
            jwt_secret_key = os.getenv("JWT_SECRET_KEY", "dev-secret-change-me")
            jwt_algorithm = "HS256"
            access_token_expire_minutes = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))
            cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")


        @lru_cache
        def get_settings() -> Settings:
            return Settings()
    """,
    "Backend/app/core/database.py": """
        from sqlalchemy import create_engine
        from sqlalchemy.orm import declarative_base, sessionmaker

        from app.core.config import get_settings


        settings = get_settings()
        connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
        engine = create_engine(settings.database_url, connect_args=connect_args, future=True)
        SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
        Base = declarative_base()


        def get_db():
            db = SessionLocal()
            try:
                yield db
            finally:
                db.close()
    """,
    "Backend/app/core/security.py": """
        from datetime import datetime, timedelta, timezone
        import hashlib
        import hmac
        import os
        from typing import Any

        import jwt

        from app.core.config import get_settings


        settings = get_settings()


        def hash_password(password: str, salt: str | None = None) -> str:
            salt = salt or os.urandom(16).hex()
            digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120_000).hex()
            return f"pbkdf2_sha256${salt}${digest}"


        def verify_password(password: str, encoded: str) -> bool:
            try:
                _, salt, digest = encoded.split("$", 2)
            except ValueError:
                return False
            candidate = hash_password(password, salt).split("$", 2)[2]
            return hmac.compare_digest(candidate, digest)


        def create_access_token(subject: str, extra: dict[str, Any] | None = None) -> str:
            expires = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
            payload: dict[str, Any] = {"sub": subject, "exp": expires}
            if extra:
                payload.update(extra)
            return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


        def decode_token(token: str) -> dict[str, Any]:
            return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    """,
    "Backend/app/models.py": """
        from datetime import datetime, date
        import uuid

        from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, func
        from sqlalchemy.orm import Mapped, mapped_column, relationship

        from app.core.database import Base


        def new_id() -> str:
            return str(uuid.uuid4())


        class TimestampMixin:
            created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
            updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


        class Gym(Base, TimestampMixin):
            __tablename__ = "gyms"
            id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
            name: Mapped[str] = mapped_column(String(160), nullable=False)
            owner_name: Mapped[str] = mapped_column(String(120), nullable=False)
            email: Mapped[str] = mapped_column(String(180), unique=True, nullable=False)
            mobile: Mapped[str] = mapped_column(String(30), nullable=False)
            address: Mapped[str | None] = mapped_column(Text)
            status: Mapped[str] = mapped_column(String(30), default="active")


        class Role(Base):
            __tablename__ = "roles"
            id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
            name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
            description: Mapped[str | None] = mapped_column(Text)


        class User(Base, TimestampMixin):
            __tablename__ = "users"
            id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
            gym_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("gyms.id"), nullable=True, index=True)
            role_id: Mapped[str] = mapped_column(String(36), ForeignKey("roles.id"), nullable=False)
            name: Mapped[str] = mapped_column(String(120), nullable=False)
            email: Mapped[str] = mapped_column(String(180), unique=True, nullable=False, index=True)
            password_hash: Mapped[str] = mapped_column(String(220), nullable=False)
            is_active: Mapped[bool] = mapped_column(Boolean, default=True)
            gym = relationship("Gym")
            role = relationship("Role")


        class Member(Base, TimestampMixin):
            __tablename__ = "members"
            id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
            gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
            user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
            name: Mapped[str] = mapped_column(String(140), nullable=False, index=True)
            mobile_number: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
            email: Mapped[str | None] = mapped_column(String(180), index=True)
            address: Mapped[str | None] = mapped_column(Text)
            emergency_contact: Mapped[str | None] = mapped_column(String(80))
            join_date: Mapped[date] = mapped_column(Date, nullable=False)
            status: Mapped[str] = mapped_column(String(30), default="active", index=True)
            qr_token: Mapped[str] = mapped_column(String(80), unique=True, default=new_id)
            gym = relationship("Gym")
            user = relationship("User")


        class MembershipPlan(Base, TimestampMixin):
            __tablename__ = "membership_plans"
            id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
            gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
            name: Mapped[str] = mapped_column(String(80), nullable=False)
            duration_months: Mapped[int] = mapped_column(Integer, nullable=False)
            price: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
            is_active: Mapped[bool] = mapped_column(Boolean, default=True)


        class Membership(Base, TimestampMixin):
            __tablename__ = "memberships"
            id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
            gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
            member_id: Mapped[str] = mapped_column(String(36), ForeignKey("members.id"), index=True, nullable=False)
            plan_id: Mapped[str] = mapped_column(String(36), ForeignKey("membership_plans.id"), nullable=False)
            start_date: Mapped[date] = mapped_column(Date, nullable=False)
            expiry_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
            status: Mapped[str] = mapped_column(String(30), default="active", index=True)
            member = relationship("Member")
            plan = relationship("MembershipPlan")


        class AttendanceRecord(Base, TimestampMixin):
            __tablename__ = "attendance_records"
            id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
            gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
            member_id: Mapped[str] = mapped_column(String(36), ForeignKey("members.id"), index=True, nullable=False)
            check_in_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
            check_out_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
            duration_minutes: Mapped[int | None] = mapped_column(Integer)
            source_type: Mapped[str] = mapped_column(String(40), default="qr_code")
            member = relationship("Member")


        class Invoice(Base, TimestampMixin):
            __tablename__ = "invoices"
            id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
            gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
            member_id: Mapped[str] = mapped_column(String(36), ForeignKey("members.id"), index=True, nullable=False)
            invoice_number: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
            amount: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
            due_amount: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
            status: Mapped[str] = mapped_column(String(30), default="pending")


        class Payment(Base, TimestampMixin):
            __tablename__ = "payments"
            id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
            gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
            member_id: Mapped[str] = mapped_column(String(36), ForeignKey("members.id"), index=True, nullable=False)
            invoice_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("invoices.id"))
            amount: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
            paid_amount: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
            due_amount: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
            payment_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
            payment_method: Mapped[str] = mapped_column(String(40), nullable=False)
            note: Mapped[str | None] = mapped_column(Text)
            member = relationship("Member")
            invoice = relationship("Invoice")


        class Notification(Base, TimestampMixin):
            __tablename__ = "notifications"
            id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
            gym_id: Mapped[str] = mapped_column(String(36), ForeignKey("gyms.id"), index=True, nullable=False)
            member_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("members.id"), index=True)
            channel: Mapped[str] = mapped_column(String(40), default="in_app")
            notification_type: Mapped[str] = mapped_column(String(60), nullable=False)
            title: Mapped[str] = mapped_column(String(160), nullable=False)
            message: Mapped[str] = mapped_column(Text, nullable=False)
            status: Mapped[str] = mapped_column(String(30), default="pending")
            scheduled_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


        class AuditLog(Base):
            __tablename__ = "audit_logs"
            id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
            gym_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("gyms.id"), index=True)
            actor_user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
            action: Mapped[str] = mapped_column(String(120), nullable=False)
            entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
            entity_id: Mapped[str | None] = mapped_column(String(36))
            created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


        Index("ix_members_gym_search", Member.gym_id, Member.name, Member.mobile_number, Member.email)
        Index("ix_memberships_gym_expiry", Membership.gym_id, Membership.expiry_date, Membership.status)
        Index("ix_attendance_gym_checkin", AttendanceRecord.gym_id, AttendanceRecord.check_in_time)
        Index("ix_payments_gym_date", Payment.gym_id, Payment.payment_date)
    """,
    "Backend/app/schemas.py": """
        from datetime import date, datetime
        from pydantic import BaseModel, EmailStr, Field


        class ORMModel(BaseModel):
            class Config:
                orm_mode = True


        class Token(BaseModel):
            access_token: str
            token_type: str = "bearer"


        class LoginRequest(BaseModel):
            email: EmailStr
            password: str


        class RoleOut(ORMModel):
            id: str
            name: str


        class UserOut(ORMModel):
            id: str
            gym_id: str | None
            name: str
            email: EmailStr
            is_active: bool
            role: RoleOut


        class GymCreate(BaseModel):
            name: str
            owner_name: str
            email: EmailStr
            mobile: str
            address: str | None = None


        class GymOut(ORMModel, GymCreate):
            id: str
            status: str


        class MemberBase(BaseModel):
            name: str
            mobile_number: str
            email: EmailStr | None = None
            address: str | None = None
            emergency_contact: str | None = None
            join_date: date
            status: str = "active"


        class MemberCreate(MemberBase):
            pass


        class MemberUpdate(BaseModel):
            name: str | None = None
            mobile_number: str | None = None
            email: EmailStr | None = None
            address: str | None = None
            emergency_contact: str | None = None
            join_date: date | None = None
            status: str | None = None


        class MemberOut(ORMModel, MemberBase):
            id: str
            gym_id: str
            qr_token: str


        class PlanCreate(BaseModel):
            name: str = Field(..., regex="^(Monthly|Quarterly|Half Yearly|Annual)$")
            duration_months: int
            price: float
            is_active: bool = True


        class PlanOut(ORMModel, PlanCreate):
            id: str
            gym_id: str


        class MembershipCreate(BaseModel):
            member_id: str
            plan_id: str
            start_date: date
            expiry_date: date
            status: str = "active"


        class MembershipOut(ORMModel, MembershipCreate):
            id: str
            gym_id: str


        class AttendanceCheckIn(BaseModel):
            qr_token: str
            source_type: str = "qr_code"


        class AttendanceCheckOut(BaseModel):
            attendance_id: str


        class AttendanceOut(ORMModel):
            id: str
            gym_id: str
            member_id: str
            check_in_time: datetime
            check_out_time: datetime | None
            duration_minutes: int | None
            source_type: str


        class PaymentCreate(BaseModel):
            member_id: str
            amount: float
            paid_amount: float
            due_amount: float
            payment_date: date
            payment_method: str
            note: str | None = None


        class PaymentOut(ORMModel, PaymentCreate):
            id: str
            gym_id: str
            invoice_id: str | None


        class NotificationCreate(BaseModel):
            member_id: str | None = None
            channel: str = "in_app"
            notification_type: str
            title: str
            message: str
            status: str = "pending"
            scheduled_for: datetime | None = None


        class NotificationOut(ORMModel, NotificationCreate):
            id: str
            gym_id: str


        class DashboardSummary(BaseModel):
            total_members: int
            active_members: int
            expiring_memberships: int
            revenue: float
            todays_attendance: int
            inactive_members: int
    """,
    "Backend/app/repositories/__init__.py": "",
    "Backend/app/repositories/base.py": """
        from typing import Any, Generic, TypeVar

        from sqlalchemy import select
        from sqlalchemy.orm import Session

        ModelT = TypeVar("ModelT")


        class BaseRepository(Generic[ModelT]):
            def __init__(self, db: Session, model: type[ModelT]):
                self.db = db
                self.model = model

            def get(self, id: str) -> ModelT | None:
                return self.db.get(self.model, id)

            def list(self, gym_id: str | None = None, limit: int = 100, offset: int = 0) -> list[ModelT]:
                stmt = select(self.model).limit(limit).offset(offset)
                if gym_id and hasattr(self.model, "gym_id"):
                    stmt = stmt.where(self.model.gym_id == gym_id)
                return list(self.db.scalars(stmt).all())

            def create(self, data: dict[str, Any]) -> ModelT:
                obj = self.model(**data)
                self.db.add(obj)
                self.db.commit()
                self.db.refresh(obj)
                return obj

            def update(self, obj: ModelT, data: dict[str, Any]) -> ModelT:
                for key, value in data.items():
                    if value is not None:
                        setattr(obj, key, value)
                self.db.commit()
                self.db.refresh(obj)
                return obj

            def delete(self, obj: ModelT) -> None:
                self.db.delete(obj)
                self.db.commit()
    """,
    "Backend/app/repositories/domain.py": """
        from datetime import date, datetime, timedelta, timezone

        from sqlalchemy import and_, func, select
        from sqlalchemy.orm import Session

        from app import models
        from app.repositories.base import BaseRepository


        class UserRepository(BaseRepository[models.User]):
            def __init__(self, db: Session):
                super().__init__(db, models.User)

            def by_email(self, email: str) -> models.User | None:
                return self.db.scalar(select(models.User).where(models.User.email == email))


        class MemberRepository(BaseRepository[models.Member]):
            def __init__(self, db: Session):
                super().__init__(db, models.Member)

            def search(self, gym_id: str, q: str | None = None) -> list[models.Member]:
                stmt = select(models.Member).where(models.Member.gym_id == gym_id)
                if q:
                    like = f"%{q.lower()}%"
                    stmt = stmt.where(
                        func.lower(models.Member.name).like(like)
                        | func.lower(models.Member.mobile_number).like(like)
                        | func.lower(models.Member.email).like(like)
                    )
                return list(self.db.scalars(stmt.order_by(models.Member.name)).all())

            def by_qr_token(self, gym_id: str, token: str) -> models.Member | None:
                return self.db.scalar(select(models.Member).where(models.Member.gym_id == gym_id, models.Member.qr_token == token))


        class MembershipRepository(BaseRepository[models.Membership]):
            def __init__(self, db: Session):
                super().__init__(db, models.Membership)

            def expiring_count(self, gym_id: str, days: int = 7) -> int:
                today = date.today()
                end = today + timedelta(days=days)
                stmt = select(func.count()).select_from(models.Membership).where(
                    models.Membership.gym_id == gym_id,
                    models.Membership.status == "active",
                    models.Membership.expiry_date.between(today, end),
                )
                return int(self.db.scalar(stmt) or 0)

            def expire_old(self, gym_id: str) -> int:
                stmt = select(models.Membership).where(
                    models.Membership.gym_id == gym_id,
                    models.Membership.status == "active",
                    models.Membership.expiry_date < date.today(),
                )
                rows = list(self.db.scalars(stmt))
                for row in rows:
                    row.status = "expired"
                self.db.commit()
                return len(rows)


        class AttendanceRepository(BaseRepository[models.AttendanceRecord]):
            def __init__(self, db: Session):
                super().__init__(db, models.AttendanceRecord)

            def open_for_member(self, gym_id: str, member_id: str) -> models.AttendanceRecord | None:
                return self.db.scalar(
                    select(models.AttendanceRecord).where(
                        models.AttendanceRecord.gym_id == gym_id,
                        models.AttendanceRecord.member_id == member_id,
                        models.AttendanceRecord.check_out_time.is_(None),
                    )
                )

            def todays_count(self, gym_id: str) -> int:
                now = datetime.now(timezone.utc)
                start = now.replace(hour=0, minute=0, second=0, microsecond=0)
                stmt = select(func.count()).select_from(models.AttendanceRecord).where(
                    models.AttendanceRecord.gym_id == gym_id,
                    models.AttendanceRecord.check_in_time >= start,
                )
                return int(self.db.scalar(stmt) or 0)


        class PaymentRepository(BaseRepository[models.Payment]):
            def __init__(self, db: Session):
                super().__init__(db, models.Payment)

            def revenue(self, gym_id: str) -> float:
                stmt = select(func.coalesce(func.sum(models.Payment.paid_amount), 0)).where(models.Payment.gym_id == gym_id)
                return float(self.db.scalar(stmt) or 0)


        class DashboardRepository:
            def __init__(self, db: Session):
                self.db = db

            def inactive_members(self, gym_id: str, days: int = 14) -> int:
                cutoff = datetime.now(timezone.utc) - timedelta(days=days)
                recent = select(models.AttendanceRecord.member_id).where(
                    models.AttendanceRecord.gym_id == gym_id,
                    models.AttendanceRecord.check_in_time >= cutoff,
                )
                stmt = select(func.count()).select_from(models.Member).where(
                    models.Member.gym_id == gym_id,
                    models.Member.status == "active",
                    models.Member.id.not_in(recent),
                )
                return int(self.db.scalar(stmt) or 0)
    """,
    "Backend/app/services/__init__.py": "",
    "Backend/app/services/auth_service.py": """
        from fastapi import HTTPException, status
        from sqlalchemy.orm import Session

        from app.core.security import create_access_token, verify_password
        from app.repositories.domain import UserRepository


        class AuthService:
            def __init__(self, db: Session):
                self.users = UserRepository(db)

            def login(self, email: str, password: str) -> str:
                user = self.users.by_email(email)
                if not user or not user.is_active or not verify_password(password, user.password_hash):
                    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
                return create_access_token(user.id, {"role": user.role.name, "gym_id": user.gym_id})
    """,
    "Backend/app/services/member_service.py": """
        from fastapi import HTTPException, status
        from sqlalchemy.orm import Session

        from app import models
        from app.repositories.domain import MemberRepository


        class MemberService:
            def __init__(self, db: Session):
                self.repo = MemberRepository(db)

            def list(self, gym_id: str, q: str | None = None) -> list[models.Member]:
                return self.repo.search(gym_id, q)

            def create(self, gym_id: str, data: dict) -> models.Member:
                return self.repo.create({**data, "gym_id": gym_id})

            def update(self, gym_id: str, member_id: str, data: dict) -> models.Member:
                member = self.repo.get(member_id)
                if not member or member.gym_id != gym_id:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")
                return self.repo.update(member, data)

            def delete(self, gym_id: str, member_id: str) -> None:
                member = self.repo.get(member_id)
                if not member or member.gym_id != gym_id:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")
                self.repo.delete(member)
    """,
    "Backend/app/services/attendance_service.py": """
        from datetime import datetime, timezone

        from fastapi import HTTPException, status
        from sqlalchemy.orm import Session

        from app import models
        from app.repositories.domain import AttendanceRepository, MemberRepository


        class AttendanceService:
            def __init__(self, db: Session):
                self.db = db
                self.attendance = AttendanceRepository(db)
                self.members = MemberRepository(db)

            def check_in(self, gym_id: str, qr_token: str, source_type: str = "qr_code") -> models.AttendanceRecord:
                member = self.members.by_qr_token(gym_id, qr_token)
                if not member:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="QR token not found")
                open_record = self.attendance.open_for_member(gym_id, member.id)
                if open_record:
                    return open_record
                return self.attendance.create({
                    "gym_id": gym_id,
                    "member_id": member.id,
                    "check_in_time": datetime.now(timezone.utc),
                    "source_type": source_type,
                })

            def check_out(self, gym_id: str, attendance_id: str) -> models.AttendanceRecord:
                record = self.attendance.get(attendance_id)
                if not record or record.gym_id != gym_id:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attendance record not found")
                now = datetime.now(timezone.utc)
                start = record.check_in_time
                if start.tzinfo is None:
                    start = start.replace(tzinfo=timezone.utc)
                record.check_out_time = now
                record.duration_minutes = max(1, int((now - start).total_seconds() // 60))
                self.db.commit()
                self.db.refresh(record)
                return record
    """,
    "Backend/app/services/dashboard_service.py": """
        from sqlalchemy import func, select
        from sqlalchemy.orm import Session

        from app import models
        from app.repositories.domain import AttendanceRepository, DashboardRepository, MembershipRepository, PaymentRepository
        from app.schemas import DashboardSummary


        class DashboardService:
            def __init__(self, db: Session):
                self.db = db
                self.memberships = MembershipRepository(db)
                self.attendance = AttendanceRepository(db)
                self.payments = PaymentRepository(db)
                self.dashboard = DashboardRepository(db)

            def summary(self, gym_id: str) -> DashboardSummary:
                self.memberships.expire_old(gym_id)
                total_members = int(self.db.scalar(select(func.count()).select_from(models.Member).where(models.Member.gym_id == gym_id)) or 0)
                active_members = int(self.db.scalar(select(func.count()).select_from(models.Member).where(models.Member.gym_id == gym_id, models.Member.status == "active")) or 0)
                return DashboardSummary(
                    total_members=total_members,
                    active_members=active_members,
                    expiring_memberships=self.memberships.expiring_count(gym_id),
                    revenue=self.payments.revenue(gym_id),
                    todays_attendance=self.attendance.todays_count(gym_id),
                    inactive_members=self.dashboard.inactive_members(gym_id),
                )
    """,
    "Backend/app/api/__init__.py": "",
    "Backend/app/api/deps.py": """
        from fastapi import Depends, HTTPException, status
        from fastapi.security import OAuth2PasswordBearer
        from sqlalchemy.orm import Session
        import jwt

        from app import models
        from app.core.config import get_settings
        from app.core.database import get_db
        from app.core.security import decode_token


        oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
        settings = get_settings()


        def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> models.User:
            try:
                payload = decode_token(token)
            except jwt.PyJWTError as exc:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from exc
            user_id = payload.get("sub")
            user = db.get(models.User, user_id)
            if not user or not user.is_active:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Inactive user")
            return user


        def require_roles(*roles: str):
            def checker(user: models.User = Depends(get_current_user)) -> models.User:
                if user.role.name not in roles:
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
                return user
            return checker


        def tenant_gym_id(user: models.User) -> str:
            if user.role.name == "super_admin" and not user.gym_id:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Super admin must select a gym scoped endpoint")
            if not user.gym_id:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is not assigned to a gym")
            return user.gym_id
    """,
    "Backend/app/api/router.py": """
        from fastapi import APIRouter

        from app.api.routes import attendance, auth, dashboard, gyms, members, memberships, notifications, payments, reports, users


        api_router = APIRouter()
        api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
        api_router.include_router(gyms.router, prefix="/gyms", tags=["gyms"])
        api_router.include_router(users.router, prefix="/users", tags=["users"])
        api_router.include_router(members.router, prefix="/members", tags=["members"])
        api_router.include_router(memberships.router, prefix="/membership-plans", tags=["membership-plans"])
        api_router.include_router(memberships.membership_router, prefix="/memberships", tags=["memberships"])
        api_router.include_router(attendance.router, prefix="/attendance", tags=["attendance"])
        api_router.include_router(payments.router, prefix="/payments", tags=["payments"])
        api_router.include_router(payments.invoice_router, prefix="/invoices", tags=["invoices"])
        api_router.include_router(notifications.router, prefix="/notifications", tags=["notifications"])
        api_router.include_router(dashboard.router, prefix="/dashboard", tags=["dashboard"])
        api_router.include_router(reports.router, prefix="/reports", tags=["reports"])
    """,
    "Backend/app/api/routes/__init__.py": "",
    "Backend/app/api/routes/auth.py": """
        from fastapi import APIRouter, Depends
        from sqlalchemy.orm import Session

        from app.api.deps import get_current_user
        from app.core.database import get_db
        from app.schemas import LoginRequest, Token, UserOut
        from app.services.auth_service import AuthService


        router = APIRouter()


        @router.post("/login", response_model=Token)
        def login(payload: LoginRequest, db: Session = Depends(get_db)):
            token = AuthService(db).login(payload.email, payload.password)
            return Token(access_token=token)


        @router.get("/me", response_model=UserOut)
        def me(current_user=Depends(get_current_user)):
            return current_user
    """,
    "Backend/app/api/routes/members.py": """
        from fastapi import APIRouter, Depends, Response, status
        from sqlalchemy.orm import Session

        from app.api.deps import require_roles, tenant_gym_id
        from app.core.database import get_db
        from app.schemas import MemberCreate, MemberOut, MemberUpdate
        from app.services.member_service import MemberService


        router = APIRouter()
        staff = require_roles("gym_owner", "receptionist", "trainer", "super_admin")
        writers = require_roles("gym_owner", "receptionist", "super_admin")


        @router.get("", response_model=list[MemberOut])
        def list_members(q: str | None = None, db: Session = Depends(get_db), user=Depends(staff)):
            return MemberService(db).list(tenant_gym_id(user), q)


        @router.post("", response_model=MemberOut, status_code=status.HTTP_201_CREATED)
        def create_member(payload: MemberCreate, db: Session = Depends(get_db), user=Depends(writers)):
            return MemberService(db).create(tenant_gym_id(user), payload.dict())


        @router.put("/{member_id}", response_model=MemberOut)
        def update_member(member_id: str, payload: MemberUpdate, db: Session = Depends(get_db), user=Depends(writers)):
            return MemberService(db).update(tenant_gym_id(user), member_id, payload.dict(exclude_unset=True))


        @router.delete("/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
        def delete_member(member_id: str, db: Session = Depends(get_db), user=Depends(writers)):
            MemberService(db).delete(tenant_gym_id(user), member_id)
            return Response(status_code=status.HTTP_204_NO_CONTENT)
    """,
    "Backend/app/api/routes/memberships.py": """
        from datetime import timedelta

        from fastapi import APIRouter, Depends, HTTPException, status
        from sqlalchemy.orm import Session

        from app import models
        from app.api.deps import require_roles, tenant_gym_id
        from app.core.database import get_db
        from app.repositories.base import BaseRepository
        from app.schemas import MembershipCreate, MembershipOut, PlanCreate, PlanOut


        router = APIRouter()
        membership_router = APIRouter()
        staff = require_roles("gym_owner", "receptionist", "trainer", "super_admin")
        writers = require_roles("gym_owner", "receptionist", "super_admin")


        @router.get("", response_model=list[PlanOut])
        def list_plans(db: Session = Depends(get_db), user=Depends(staff)):
            return BaseRepository(db, models.MembershipPlan).list(tenant_gym_id(user))


        @router.post("", response_model=PlanOut, status_code=status.HTTP_201_CREATED)
        def create_plan(payload: PlanCreate, db: Session = Depends(get_db), user=Depends(writers)):
            return BaseRepository(db, models.MembershipPlan).create({**payload.dict(), "gym_id": tenant_gym_id(user)})


        @membership_router.get("", response_model=list[MembershipOut])
        def list_memberships(db: Session = Depends(get_db), user=Depends(staff)):
            return BaseRepository(db, models.Membership).list(tenant_gym_id(user))


        @membership_router.post("", response_model=MembershipOut, status_code=status.HTTP_201_CREATED)
        def create_membership(payload: MembershipCreate, db: Session = Depends(get_db), user=Depends(writers)):
            gym_id = tenant_gym_id(user)
            member = db.get(models.Member, payload.member_id)
            plan = db.get(models.MembershipPlan, payload.plan_id)
            if not member or member.gym_id != gym_id or not plan or plan.gym_id != gym_id:
                raise HTTPException(status_code=404, detail="Member or plan not found")
            data = payload.dict()
            if data["expiry_date"] <= data["start_date"]:
                data["expiry_date"] = data["start_date"] + timedelta(days=30 * plan.duration_months)
            return BaseRepository(db, models.Membership).create({**data, "gym_id": gym_id})
    """,
    "Backend/app/api/routes/attendance.py": """
        from fastapi import APIRouter, Depends, status
        from sqlalchemy.orm import Session

        from app import models
        from app.api.deps import require_roles, tenant_gym_id
        from app.core.database import get_db
        from app.repositories.base import BaseRepository
        from app.schemas import AttendanceCheckIn, AttendanceCheckOut, AttendanceOut
        from app.services.attendance_service import AttendanceService


        router = APIRouter()
        staff = require_roles("gym_owner", "receptionist", "trainer", "super_admin")


        @router.get("", response_model=list[AttendanceOut])
        def list_attendance(db: Session = Depends(get_db), user=Depends(staff)):
            return BaseRepository(db, models.AttendanceRecord).list(tenant_gym_id(user), limit=200)


        @router.post("/check-in", response_model=AttendanceOut, status_code=status.HTTP_201_CREATED)
        def check_in(payload: AttendanceCheckIn, db: Session = Depends(get_db), user=Depends(staff)):
            return AttendanceService(db).check_in(tenant_gym_id(user), payload.qr_token, payload.source_type)


        @router.post("/check-out", response_model=AttendanceOut)
        def check_out(payload: AttendanceCheckOut, db: Session = Depends(get_db), user=Depends(staff)):
            return AttendanceService(db).check_out(tenant_gym_id(user), payload.attendance_id)
    """,
    "Backend/app/api/routes/payments.py": """
        from fastapi import APIRouter, Depends, HTTPException, status
        from sqlalchemy.orm import Session

        from app import models
        from app.api.deps import require_roles, tenant_gym_id
        from app.core.database import get_db
        from app.repositories.base import BaseRepository
        from app.schemas import PaymentCreate, PaymentOut


        router = APIRouter()
        invoice_router = APIRouter()
        staff = require_roles("gym_owner", "receptionist", "super_admin")


        @router.get("", response_model=list[PaymentOut])
        def list_payments(db: Session = Depends(get_db), user=Depends(staff)):
            return BaseRepository(db, models.Payment).list(tenant_gym_id(user), limit=200)


        @router.get("/history", response_model=list[PaymentOut])
        def history(member_id: str | None = None, db: Session = Depends(get_db), user=Depends(staff)):
            rows = BaseRepository(db, models.Payment).list(tenant_gym_id(user), limit=500)
            return [row for row in rows if not member_id or row.member_id == member_id]


        @router.post("", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
        def create_payment(payload: PaymentCreate, db: Session = Depends(get_db), user=Depends(staff)):
            gym_id = tenant_gym_id(user)
            member = db.get(models.Member, payload.member_id)
            if not member or member.gym_id != gym_id:
                raise HTTPException(status_code=404, detail="Member not found")
            return BaseRepository(db, models.Payment).create({**payload.dict(), "gym_id": gym_id})


        @invoice_router.get("")
        def list_invoices(db: Session = Depends(get_db), user=Depends(staff)):
            return BaseRepository(db, models.Invoice).list(tenant_gym_id(user), limit=200)
    """,
    "Backend/app/api/routes/notifications.py": """
        from fastapi import APIRouter, Depends, status
        from sqlalchemy.orm import Session

        from app import models
        from app.api.deps import require_roles, tenant_gym_id
        from app.core.database import get_db
        from app.repositories.base import BaseRepository
        from app.schemas import NotificationCreate, NotificationOut


        router = APIRouter()
        staff = require_roles("gym_owner", "receptionist", "trainer", "super_admin")


        @router.get("", response_model=list[NotificationOut])
        def list_notifications(db: Session = Depends(get_db), user=Depends(staff)):
            return BaseRepository(db, models.Notification).list(tenant_gym_id(user), limit=200)


        @router.post("", response_model=NotificationOut, status_code=status.HTTP_201_CREATED)
        def create_notification(payload: NotificationCreate, db: Session = Depends(get_db), user=Depends(staff)):
            return BaseRepository(db, models.Notification).create({**payload.dict(), "gym_id": tenant_gym_id(user)})
    """,
    "Backend/app/api/routes/dashboard.py": """
        from fastapi import APIRouter, Depends
        from sqlalchemy.orm import Session

        from app.api.deps import require_roles, tenant_gym_id
        from app.core.database import get_db
        from app.schemas import DashboardSummary
        from app.services.dashboard_service import DashboardService


        router = APIRouter()


        @router.get("/summary", response_model=DashboardSummary)
        def summary(db: Session = Depends(get_db), user=Depends(require_roles("gym_owner", "receptionist", "trainer", "super_admin"))):
            return DashboardService(db).summary(tenant_gym_id(user))
    """,
    "Backend/app/api/routes/reports.py": """
        from fastapi import APIRouter, Depends
        from sqlalchemy.orm import Session

        from app.api.deps import require_roles, tenant_gym_id
        from app.core.database import get_db
        from app.services.dashboard_service import DashboardService


        router = APIRouter()


        @router.get("/business-overview")
        def business_overview(db: Session = Depends(get_db), user=Depends(require_roles("gym_owner", "receptionist", "trainer", "super_admin"))):
            summary = DashboardService(db).summary(tenant_gym_id(user))
            return {
                "summary": summary.dict(),
                "recommendations": [
                    "Follow up with inactive members older than 14 days.",
                    "Send renewal reminders 7 days before expiry.",
                    "Review due balances weekly.",
                ],
            }
    """,
    "Backend/app/api/routes/gyms.py": """
        from fastapi import APIRouter, Depends, status
        from sqlalchemy.orm import Session

        from app import models
        from app.api.deps import require_roles
        from app.core.database import get_db
        from app.repositories.base import BaseRepository
        from app.schemas import GymCreate, GymOut


        router = APIRouter()


        @router.get("", response_model=list[GymOut])
        def list_gyms(db: Session = Depends(get_db), user=Depends(require_roles("super_admin"))):
            return BaseRepository(db, models.Gym).list()


        @router.post("", response_model=GymOut, status_code=status.HTTP_201_CREATED)
        def create_gym(payload: GymCreate, db: Session = Depends(get_db), user=Depends(require_roles("super_admin"))):
            return BaseRepository(db, models.Gym).create(payload.dict())
    """,
    "Backend/app/api/routes/users.py": """
        from fastapi import APIRouter, Depends
        from sqlalchemy.orm import Session

        from app import models
        from app.api.deps import require_roles, tenant_gym_id
        from app.core.database import get_db
        from app.repositories.base import BaseRepository
        from app.schemas import UserOut


        router = APIRouter()


        @router.get("", response_model=list[UserOut])
        def list_users(db: Session = Depends(get_db), user=Depends(require_roles("gym_owner", "super_admin"))):
            if user.role.name == "super_admin":
                return BaseRepository(db, models.User).list()
            return BaseRepository(db, models.User).list(tenant_gym_id(user))
    """,
    "Backend/app/main.py": """
        from fastapi import FastAPI
        from fastapi.middleware.cors import CORSMiddleware

        from app.api.router import api_router
        from app.core.config import get_settings
        from app.core.database import Base, engine
        from app import models  # noqa: F401


        settings = get_settings()
        Base.metadata.create_all(bind=engine)

        app = FastAPI(title=settings.app_name, version="0.1.0")
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
        app.include_router(api_router, prefix=settings.api_prefix)


        @app.get("/health")
        def health():
            return {"status": "ok", "service": "gymflow-api"}
    """,
    "Backend/app/seed.py": """
        from datetime import date, datetime, timedelta, timezone

        from app import models
        from app.core.database import Base, SessionLocal, engine
        from app.core.security import hash_password


        def run() -> None:
            Base.metadata.create_all(bind=engine)
            db = SessionLocal()
            try:
                if db.query(models.User).filter(models.User.email == "owner@gymflow.example.com").first():
                    return
                roles = {name: models.Role(name=name, description=f"{name} role") for name in ["super_admin", "gym_owner", "receptionist", "trainer", "member"]}
                db.add_all(roles.values())
                gym = models.Gym(name="GymFlow Demo Fitness", owner_name="Aarav Sharma", email="demo@gymflow.example.com", mobile="+91 90000 00000", address="MG Road, Bengaluru")
                db.add(gym)
                db.flush()
                users = [
                    models.User(gym_id=None, role=roles["super_admin"], name="Super Admin", email="admin@gymflow.example.com", password_hash=hash_password("password123")),
                    models.User(gym_id=gym.id, role=roles["gym_owner"], name="Aarav Owner", email="owner@gymflow.example.com", password_hash=hash_password("password123")),
                    models.User(gym_id=gym.id, role=roles["receptionist"], name="Riya Reception", email="reception@gymflow.example.com", password_hash=hash_password("password123")),
                    models.User(gym_id=gym.id, role=roles["trainer"], name="Kabir Trainer", email="trainer@gymflow.example.com", password_hash=hash_password("password123")),
                    models.User(gym_id=gym.id, role=roles["member"], name="Neha Member", email="member@gymflow.example.com", password_hash=hash_password("password123")),
                ]
                db.add_all(users)
                db.flush()
                plans = [
                    models.MembershipPlan(gym_id=gym.id, name="Monthly", duration_months=1, price=1999),
                    models.MembershipPlan(gym_id=gym.id, name="Quarterly", duration_months=3, price=5499),
                    models.MembershipPlan(gym_id=gym.id, name="Half Yearly", duration_months=6, price=9999),
                    models.MembershipPlan(gym_id=gym.id, name="Annual", duration_months=12, price=17999),
                ]
                db.add_all(plans)
                db.flush()
                members = [
                    models.Member(gym_id=gym.id, user_id=users[-1].id, name="Neha Kapoor", mobile_number="+91 98765 11111", email="neha@example.com", address="Indiranagar", emergency_contact="+91 90000 11111", join_date=date.today() - timedelta(days=38), status="active"),
                    models.Member(gym_id=gym.id, name="Rohan Mehta", mobile_number="+91 98765 22222", email="rohan@example.com", address="Koramangala", emergency_contact="+91 90000 22222", join_date=date.today() - timedelta(days=82), status="active"),
                    models.Member(gym_id=gym.id, name="Sara Khan", mobile_number="+91 98765 33333", email="sara@example.com", address="HSR Layout", emergency_contact="+91 90000 33333", join_date=date.today() - timedelta(days=130), status="inactive"),
                ]
                db.add_all(members)
                db.flush()
                db.add_all([
                    models.Membership(gym_id=gym.id, member_id=members[0].id, plan_id=plans[0].id, start_date=date.today() - timedelta(days=22), expiry_date=date.today() + timedelta(days=8), status="active"),
                    models.Membership(gym_id=gym.id, member_id=members[1].id, plan_id=plans[1].id, start_date=date.today() - timedelta(days=85), expiry_date=date.today() + timedelta(days=5), status="active"),
                    models.Membership(gym_id=gym.id, member_id=members[2].id, plan_id=plans[0].id, start_date=date.today() - timedelta(days=50), expiry_date=date.today() - timedelta(days=20), status="expired"),
                ])
                db.add_all([
                    models.AttendanceRecord(gym_id=gym.id, member_id=members[0].id, check_in_time=datetime.now(timezone.utc) - timedelta(hours=2), check_out_time=datetime.now(timezone.utc) - timedelta(hours=1), duration_minutes=61),
                    models.Payment(gym_id=gym.id, member_id=members[0].id, amount=1999, paid_amount=1999, due_amount=0, payment_date=date.today() - timedelta(days=22), payment_method="UPI"),
                    models.Payment(gym_id=gym.id, member_id=members[1].id, amount=5499, paid_amount=3000, due_amount=2499, payment_date=date.today() - timedelta(days=84), payment_method="Card"),
                    models.Notification(gym_id=gym.id, member_id=members[1].id, notification_type="membership_expiry", title="Membership expiring soon", message="Your quarterly membership expires in 5 days.", status="pending"),
                ])
                db.commit()
            finally:
                db.close()


        if __name__ == "__main__":
            run()
            print("Seed data created.")
    """,
    "Backend/tests/test_api.py": """
        import os
        from pathlib import Path

        os.environ["DATABASE_URL"] = "sqlite:///./test_gymflow.db"
        os.environ["JWT_SECRET_KEY"] = "test-secret"

        from fastapi.testclient import TestClient

        from app import seed
        from app.core.database import Base, engine
        from app.main import app


        def setup_module():
            db_file = Path("test_gymflow.db")
            if db_file.exists():
                db_file.unlink()
            Base.metadata.drop_all(bind=engine)
            Base.metadata.create_all(bind=engine)
            seed.run()


        client = TestClient(app)


        def token(email="owner@gymflow.example.com"):
            response = client.post("/api/v1/auth/login", json={"email": email, "password": "password123"})
            assert response.status_code == 200, response.text
            return response.json()["access_token"]


        def headers(email="owner@gymflow.example.com"):
            return {"Authorization": f"Bearer {token(email)}"}


        def test_login_and_me():
            response = client.get("/api/v1/auth/me", headers=headers())
            assert response.status_code == 200
            assert response.json()["role"]["name"] == "gym_owner"


        def test_dashboard_summary():
            response = client.get("/api/v1/dashboard/summary", headers=headers())
            assert response.status_code == 200
            body = response.json()
            assert body["total_members"] >= 3
            assert "revenue" in body


        def test_member_crud_and_search():
            payload = {
                "name": "Test Member",
                "mobile_number": "+91 99999 00000",
                "email": "test.member@example.com",
                "address": "Test Address",
                "emergency_contact": "+91 90000 00001",
                "join_date": "2026-06-14",
                "status": "active",
            }
            created = client.post("/api/v1/members", json=payload, headers=headers())
            assert created.status_code == 201, created.text
            member_id = created.json()["id"]
            searched = client.get("/api/v1/members?q=Test", headers=headers())
            assert any(row["id"] == member_id for row in searched.json())
            updated = client.put(f"/api/v1/members/{member_id}", json={"status": "inactive"}, headers=headers())
            assert updated.json()["status"] == "inactive"


        def test_attendance_qr_flow():
            members = client.get("/api/v1/members", headers=headers()).json()
            qr_token = members[0]["qr_token"]
            check_in = client.post("/api/v1/attendance/check-in", json={"qr_token": qr_token}, headers=headers())
            assert check_in.status_code == 201
            check_out = client.post("/api/v1/attendance/check-out", json={"attendance_id": check_in.json()["id"]}, headers=headers())
            assert check_out.status_code == 200
            assert check_out.json()["duration_minutes"] >= 1


        def test_rbac_blocks_member_from_member_list():
            response = client.get("/api/v1/members", headers=headers("member@gymflow.example.com"))
            assert response.status_code == 403
    """,
}


FRONTEND_FILES = {
    "Frontend/package.json": """
        {
          "name": "gymflow-frontend",
          "version": "0.1.0",
          "private": true,
          "scripts": {
            "dev": "next dev",
            "build": "next build",
            "start": "next start",
            "lint": "eslint .",
            "typecheck": "tsc --noEmit"
          },
          "dependencies": {
            "@types/node": "20.11.30",
            "@types/react": "18.2.67",
            "@types/react-dom": "18.2.22",
            "autoprefixer": "10.4.19",
            "clsx": "2.1.0",
            "lucide-react": "0.468.0",
            "next": "16.2.9",
            "postcss": "8.5.10",
            "react": "18.2.0",
            "react-dom": "18.2.0",
            "tailwind-merge": "2.2.2",
            "tailwindcss": "3.4.3",
            "typescript": "5.4.5"
          },
          "devDependencies": {
            "eslint": "9.29.0",
            "eslint-config-next": "16.2.9"
          },
          "overrides": {
            "postcss": "8.5.10"
          }
        }
    """,
    "Frontend/Dockerfile": """
        FROM node:20-alpine AS deps
        WORKDIR /app
        COPY package.json package-lock.json* ./
        RUN npm install

        FROM node:20-alpine AS builder
        WORKDIR /app
        ARG NEXT_PUBLIC_API_BASE_URL
        ENV NEXT_PUBLIC_API_BASE_URL=$NEXT_PUBLIC_API_BASE_URL
        COPY --from=deps /app/node_modules ./node_modules
        COPY . .
        RUN npm run build

        FROM node:20-alpine AS runner
        WORKDIR /app
        ENV NODE_ENV=production
        COPY --from=builder /app/.next ./.next
        COPY --from=builder /app/public ./public
        COPY --from=builder /app/package.json ./package.json
        COPY --from=builder /app/node_modules ./node_modules
        EXPOSE 3000
        CMD ["npm", "run", "start"]
    """,
    "Frontend/next.config.mjs": """
        /** @type {import('next').NextConfig} */
        const nextConfig = {
          output: "standalone"
        };

        export default nextConfig;
    """,
    "Frontend/eslint.config.mjs": """
        import nextVitals from "eslint-config-next/core-web-vitals";

        const config = [
          ...nextVitals,
          {
            rules: {
              "react-hooks/set-state-in-effect": "off"
            }
          }
        ];

        export default config;
    """,
    "Frontend/tsconfig.json": """
        {
          "compilerOptions": {
            "target": "es5",
            "lib": ["dom", "dom.iterable", "esnext"],
            "allowJs": true,
            "skipLibCheck": true,
            "strict": true,
            "noEmit": true,
            "esModuleInterop": true,
            "module": "esnext",
            "moduleResolution": "bundler",
            "resolveJsonModule": true,
            "isolatedModules": true,
            "jsx": "react-jsx",
            "incremental": true,
            "plugins": [{"name": "next"}],
            "paths": {"@/*": ["./*"]}
          },
          "include": ["next-env.d.ts", "**/*.ts", "**/*.tsx", ".next/types/**/*.ts", ".next/dev/types/**/*.ts"],
          "exclude": ["node_modules"]
        }
    """,
    "Frontend/next-env.d.ts": """
        /// <reference types="next" />
        /// <reference types="next/image-types/global" />
    """,
    "Frontend/postcss.config.js": """
        module.exports = {
          plugins: {
            tailwindcss: {},
            autoprefixer: {}
          }
        };
    """,
    "Frontend/tailwind.config.ts": """
        import type { Config } from "tailwindcss";

        const config: Config = {
          content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
          theme: {
            extend: {
              colors: {
                border: "#d9e2e7",
                ink: "#10202a",
                muted: "#60717c",
                brand: "#0f766e",
                accent: "#2563eb",
                surface: "#f6f8fa"
              },
              boxShadow: {
                soft: "0 10px 30px rgba(15, 23, 42, 0.08)"
              }
            }
          },
          plugins: []
        };

        export default config;
    """,
    "Frontend/app/globals.css": """
        @tailwind base;
        @tailwind components;
        @tailwind utilities;

        * {
          box-sizing: border-box;
        }

        body {
          margin: 0;
          color: #10202a;
          background: #f6f8fa;
        }

        input, select, textarea, button {
          font: inherit;
        }

        .focus-ring {
          @apply focus:outline-none focus:ring-2 focus:ring-brand/30 focus:border-brand;
        }
    """,
    "Frontend/app/layout.tsx": """
        import type { Metadata } from "next";
        import "./globals.css";

        export const metadata: Metadata = {
          title: "GymFlow",
          description: "Smart Gym Management Platform"
        };

        export default function RootLayout({ children }: { children: React.ReactNode }) {
          return (
            <html lang="en">
              <body>{children}</body>
            </html>
          );
        }
    """,
    "Frontend/lib/types.ts": """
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
    """,
    "Frontend/lib/api.ts": """
        const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

        export function getToken() {
          if (typeof window === "undefined") return null;
          return window.localStorage.getItem("gymflow_token");
        }

        export function setToken(token: string) {
          window.localStorage.setItem("gymflow_token", token);
        }

        export function clearToken() {
          window.localStorage.removeItem("gymflow_token");
        }

        export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
          const token = getToken();
          const response = await fetch(`${API_BASE}${path}`, {
            ...options,
            headers: {
              "Content-Type": "application/json",
              ...(token ? { Authorization: `Bearer ${token}` } : {}),
              ...(options.headers || {})
            }
          });
          if (!response.ok) {
            const text = await response.text();
            throw new Error(text || `Request failed: ${response.status}`);
          }
          if (response.status === 204) return undefined as T;
          return response.json() as Promise<T>;
        }
    """,
    "Frontend/components/ui.tsx": """
        import { clsx, type ClassValue } from "clsx";
        import { twMerge } from "tailwind-merge";

        export function cn(...inputs: ClassValue[]) {
          return twMerge(clsx(inputs));
        }

        export function Button({ className, ...props }: React.ButtonHTMLAttributes<HTMLButtonElement>) {
          return (
            <button
              className={cn(
                "inline-flex h-10 items-center justify-center gap-2 rounded-md bg-brand px-4 text-sm font-semibold text-white shadow-sm transition hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-60",
                className
              )}
              {...props}
            />
          );
        }

        export function Input({ className, ...props }: React.InputHTMLAttributes<HTMLInputElement>) {
          return <input className={cn("focus-ring block h-10 w-full rounded-md border border-border bg-white px-3 text-sm", className)} {...props} />;
        }

        export function Card({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
          return <div className={cn("rounded-lg border border-border bg-white shadow-soft", className)} {...props} />;
        }
    """,
    "Frontend/components/app-shell.tsx": """
        "use client";

        import Link from "next/link";
        import { usePathname, useRouter } from "next/navigation";
        import { Activity, Bell, CreditCard, LayoutDashboard, LogOut, Menu, QrCode, Users, ClipboardList, BarChart3 } from "lucide-react";
        import { clearToken } from "@/lib/api";
        import { Button } from "@/components/ui";
        import { useState } from "react";

        const nav = [
          { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
          { href: "/members", label: "Members", icon: Users },
          { href: "/memberships", label: "Memberships", icon: ClipboardList },
          { href: "/attendance", label: "Attendance", icon: QrCode },
          { href: "/payments", label: "Payments", icon: CreditCard },
          { href: "/notifications", label: "Notifications", icon: Bell },
          { href: "/reports", label: "Reports", icon: BarChart3 }
        ];

        export function AppShell({ children }: { children: React.ReactNode }) {
          const pathname = usePathname();
          const router = useRouter();
          const [open, setOpen] = useState(false);

          function logout() {
            clearToken();
            router.push("/login");
          }

          return (
            <div className="min-h-screen bg-surface">
              <aside className={`fixed inset-y-0 left-0 z-30 w-68 border-r border-border bg-white px-4 py-5 transition md:w-64 ${open ? "translate-x-0" : "-translate-x-full md:translate-x-0"}`}>
                <div className="mb-7 flex items-center gap-3 px-2">
                  <div className="flex h-10 w-10 items-center justify-center rounded-md bg-brand text-white"><Activity size={22} /></div>
                  <div>
                    <div className="text-lg font-bold text-ink">GymFlow</div>
                    <div className="text-xs font-medium text-muted">Smart Gym SaaS</div>
                  </div>
                </div>
                <nav className="space-y-1">
                  {nav.map((item) => {
                    const active = pathname === item.href;
                    const Icon = item.icon;
                    return (
                      <Link key={item.href} href={item.href} className={`flex h-10 items-center gap-3 rounded-md px-3 text-sm font-semibold ${active ? "bg-teal-50 text-brand" : "text-slate-600 hover:bg-slate-100"}`}>
                        <Icon size={18} />
                        {item.label}
                      </Link>
                    );
                  })}
                </nav>
                <Button className="mt-8 w-full bg-slate-900 hover:bg-slate-700" onClick={logout}><LogOut size={16} />Sign out</Button>
              </aside>
              <div className="md:pl-64">
                <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-border bg-white/95 px-4 backdrop-blur md:px-8">
                  <button className="rounded-md border border-border p-2 md:hidden" onClick={() => setOpen(!open)} aria-label="Toggle menu"><Menu size={20} /></button>
                  <div>
                    <div className="text-sm font-semibold text-muted">Demo Gym</div>
                    <div className="text-xs text-muted">Multi-tenant owner workspace</div>
                  </div>
                </header>
                <main className="px-4 py-6 md:px-8">{children}</main>
              </div>
            </div>
          );
        }
    """,
    "Frontend/app/page.tsx": """
        import { redirect } from "next/navigation";

        export default function Home() {
          redirect("/login");
        }
    """,
    "Frontend/app/login/page.tsx": """
        "use client";

        import { useState } from "react";
        import { useRouter } from "next/navigation";
        import { Activity } from "lucide-react";
        import { Button, Card, Input } from "@/components/ui";
        import { setToken } from "@/lib/api";

        export default function LoginPage() {
          const router = useRouter();
          const [email, setEmail] = useState("owner@gymflow.example.com");
          const [password, setPassword] = useState("password123");
          const [error, setError] = useState("");
          const [loading, setLoading] = useState(false);

          async function submit(event: React.FormEvent) {
            event.preventDefault();
            setLoading(true);
            setError("");
            try {
              const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1"}/auth/login`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ email, password })
              });
              if (!response.ok) throw new Error("Invalid credentials or API unavailable");
              const data = await response.json();
              setToken(data.access_token);
              router.push("/dashboard");
            } catch (err) {
              setError(err instanceof Error ? err.message : "Login failed");
            } finally {
              setLoading(false);
            }
          }

          return (
            <main className="grid min-h-screen place-items-center bg-surface px-4">
              <Card className="w-full max-w-md p-6">
                <div className="mb-6 flex items-center gap-3">
                  <div className="flex h-11 w-11 items-center justify-center rounded-md bg-brand text-white"><Activity /></div>
                  <div>
                    <h1 className="text-2xl font-bold text-ink">GymFlow</h1>
                    <p className="text-sm text-muted">Sign in to your gym workspace</p>
                  </div>
                </div>
                <form onSubmit={submit} className="space-y-4">
                  <label className="block text-sm font-semibold">Email<Input className="mt-1" value={email} onChange={(e) => setEmail(e.target.value)} /></label>
                  <label className="block text-sm font-semibold">Password<Input className="mt-1" type="password" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
                  {error ? <div className="rounded-md bg-red-50 px-3 py-2 text-sm font-medium text-red-700">{error}</div> : null}
                  <Button className="w-full" disabled={loading}>{loading ? "Signing in..." : "Sign in"}</Button>
                </form>
              </Card>
            </main>
          );
        }
    """,
    "Frontend/app/(app)/layout.tsx": """
        import { AppShell } from "@/components/app-shell";

        export default function ProtectedLayout({ children }: { children: React.ReactNode }) {
          return <AppShell>{children}</AppShell>;
        }
    """,
    "Frontend/app/(app)/dashboard/page.tsx": """
        "use client";

        import { useEffect, useState } from "react";
        import { AlertTriangle, CalendarClock, CreditCard, UserCheck, Users, QrCode } from "lucide-react";
        import { api } from "@/lib/api";
        import type { DashboardSummary } from "@/lib/types";
        import { Card } from "@/components/ui";

        const items = [
          ["total_members", "Total Members", Users],
          ["active_members", "Active Members", UserCheck],
          ["expiring_memberships", "Expiring", CalendarClock],
          ["revenue", "Revenue", CreditCard],
          ["todays_attendance", "Today Attendance", QrCode],
          ["inactive_members", "Inactive", AlertTriangle]
        ] as const;

        export default function DashboardPage() {
          const [summary, setSummary] = useState<DashboardSummary | null>(null);
          const [error, setError] = useState("");

          useEffect(() => {
            api<DashboardSummary>("/dashboard/summary").then(setSummary).catch((e) => setError(e.message));
          }, []);

          return (
            <section>
              <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
                <div>
                  <h1 className="text-2xl font-bold text-ink">Dashboard</h1>
                  <p className="text-sm text-muted">Live operating snapshot for owners and front desk teams.</p>
                </div>
              </div>
              {error ? <Card className="mb-4 border-red-200 bg-red-50 p-4 text-red-700">{error}</Card> : null}
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {items.map(([key, label, Icon]) => (
                  <Card key={key} className="p-5">
                    <div className="flex items-center justify-between">
                      <div className="text-sm font-semibold text-muted">{label}</div>
                      <Icon className="text-brand" size={20} />
                    </div>
                    <div className="mt-4 text-3xl font-bold text-ink">
                      {summary ? (key === "revenue" ? `₹${summary[key].toLocaleString()}` : summary[key]) : "—"}
                    </div>
                  </Card>
                ))}
              </div>
            </section>
          );
        }
    """,
    "Frontend/app/(app)/members/page.tsx": """
        "use client";

        import { useEffect, useState } from "react";
        import { Plus, Search } from "lucide-react";
        import { api } from "@/lib/api";
        import type { Member } from "@/lib/types";
        import { Button, Card, Input } from "@/components/ui";

        export default function MembersPage() {
          const [members, setMembers] = useState<Member[]>([]);
          const [q, setQ] = useState("");
          const [error, setError] = useState("");

          async function load(search = "") {
            try {
              setMembers(await api<Member[]>(`/members${search ? `?q=${encodeURIComponent(search)}` : ""}`));
            } catch (e) {
              setError(e instanceof Error ? e.message : "Could not load members");
            }
          }

          useEffect(() => { load(); }, []);

          return (
            <section>
              <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
                <div><h1 className="text-2xl font-bold">Members</h1><p className="text-sm text-muted">Search, track, and manage every gym member.</p></div>
                <Button><Plus size={16} />New member</Button>
              </div>
              <Card className="mb-4 p-4">
                <div className="flex gap-2"><Input placeholder="Search name, mobile, email" value={q} onChange={(e) => setQ(e.target.value)} /><Button onClick={() => load(q)}><Search size={16} />Search</Button></div>
              </Card>
              {error ? <Card className="mb-4 border-red-200 bg-red-50 p-4 text-red-700">{error}</Card> : null}
              <Card className="overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[760px] text-left text-sm">
                    <thead className="bg-slate-50 text-xs uppercase text-muted"><tr><th className="p-3">Name</th><th className="p-3">Mobile</th><th className="p-3">Email</th><th className="p-3">Join date</th><th className="p-3">Status</th><th className="p-3">QR token</th></tr></thead>
                    <tbody>{members.map((m) => <tr key={m.id} className="border-t border-border"><td className="p-3 font-semibold">{m.name}</td><td className="p-3">{m.mobile_number}</td><td className="p-3">{m.email}</td><td className="p-3">{m.join_date}</td><td className="p-3"><span className="rounded-full bg-teal-50 px-2 py-1 text-xs font-bold text-brand">{m.status}</span></td><td className="p-3 font-mono text-xs">{m.qr_token.slice(0, 12)}</td></tr>)}</tbody>
                  </table>
                </div>
              </Card>
            </section>
          );
        }
    """,
    "Frontend/app/(app)/memberships/page.tsx": """
        "use client";

        import { useEffect, useState } from "react";
        import { api } from "@/lib/api";
        import { Card } from "@/components/ui";

        type Plan = { id: string; name: string; duration_months: number; price: number; is_active: boolean };
        type Membership = { id: string; member_id: string; plan_id: string; start_date: string; expiry_date: string; status: string };

        export default function MembershipsPage() {
          const [plans, setPlans] = useState<Plan[]>([]);
          const [memberships, setMemberships] = useState<Membership[]>([]);
          useEffect(() => {
            api<Plan[]>("/membership-plans").then(setPlans).catch(console.error);
            api<Membership[]>("/memberships").then(setMemberships).catch(console.error);
          }, []);
          return (
            <section>
              <h1 className="text-2xl font-bold">Memberships</h1>
              <p className="mb-5 text-sm text-muted">Plans, expiry windows, and renewal readiness.</p>
              <div className="grid gap-4 lg:grid-cols-4">{plans.map((p) => <Card key={p.id} className="p-4"><div className="font-bold">{p.name}</div><div className="mt-2 text-2xl font-bold">₹{Number(p.price).toLocaleString()}</div><div className="text-sm text-muted">{p.duration_months} month duration</div></Card>)}</div>
              <Card className="mt-5 overflow-hidden"><table className="w-full text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-muted"><tr><th className="p-3">Member</th><th className="p-3">Plan</th><th className="p-3">Start</th><th className="p-3">Expiry</th><th className="p-3">Status</th></tr></thead><tbody>{memberships.map((m) => <tr key={m.id} className="border-t border-border"><td className="p-3 font-mono text-xs">{m.member_id.slice(0, 8)}</td><td className="p-3 font-mono text-xs">{m.plan_id.slice(0, 8)}</td><td className="p-3">{m.start_date}</td><td className="p-3">{m.expiry_date}</td><td className="p-3 font-semibold">{m.status}</td></tr>)}</tbody></table></Card>
            </section>
          );
        }
    """,
    "Frontend/app/(app)/attendance/page.tsx": """
        "use client";

        import { useEffect, useState } from "react";
        import { QrCode, LogIn } from "lucide-react";
        import { api } from "@/lib/api";
        import type { Member } from "@/lib/types";
        import { Button, Card, Input } from "@/components/ui";

        export default function AttendancePage() {
          const [members, setMembers] = useState<Member[]>([]);
          const [token, setToken] = useState("");
          const [message, setMessage] = useState("");
          useEffect(() => { api<Member[]>("/members").then((rows) => { setMembers(rows); setToken(rows[0]?.qr_token || ""); }).catch(console.error); }, []);
          async function checkIn() {
            const result = await api<{ id: string }>("/attendance/check-in", { method: "POST", body: JSON.stringify({ qr_token: token }) });
            setMessage(`Checked in attendance ${result.id.slice(0, 8)}`);
          }
          return (
            <section>
              <h1 className="text-2xl font-bold">Attendance</h1>
              <p className="mb-5 text-sm text-muted">QR attendance today, adapter-ready for RFID and biometrics later.</p>
              <div className="grid gap-4 lg:grid-cols-[360px_1fr]">
                <Card className="p-5"><QrCode className="mb-4 text-brand" size={42} /><label className="text-sm font-semibold">QR token<Input className="mt-2 font-mono text-xs" value={token} onChange={(e) => setToken(e.target.value)} /></label><Button className="mt-4 w-full" onClick={checkIn}><LogIn size={16} />Check in</Button>{message ? <div className="mt-3 rounded-md bg-teal-50 p-3 text-sm font-semibold text-brand">{message}</div> : null}</Card>
                <Card className="overflow-hidden"><table className="w-full text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-muted"><tr><th className="p-3">Member</th><th className="p-3">QR token</th><th className="p-3">Status</th></tr></thead><tbody>{members.map((m) => <tr key={m.id} className="border-t border-border"><td className="p-3 font-semibold">{m.name}</td><td className="p-3 font-mono text-xs">{m.qr_token}</td><td className="p-3">{m.status}</td></tr>)}</tbody></table></Card>
              </div>
            </section>
          );
        }
    """,
    "Frontend/app/(app)/payments/page.tsx": """
        "use client";

        import { useEffect, useState } from "react";
        import { api } from "@/lib/api";
        import type { Payment } from "@/lib/types";
        import { Card } from "@/components/ui";

        export default function PaymentsPage() {
          const [payments, setPayments] = useState<Payment[]>([]);
          useEffect(() => { api<Payment[]>("/payments").then(setPayments).catch(console.error); }, []);
          return (
            <section>
              <h1 className="text-2xl font-bold">Payments</h1>
              <p className="mb-5 text-sm text-muted">Manual payment tracking for cash, UPI, card, and bank payments.</p>
              <Card className="overflow-hidden"><table className="w-full text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-muted"><tr><th className="p-3">Date</th><th className="p-3">Method</th><th className="p-3">Amount</th><th className="p-3">Paid</th><th className="p-3">Due</th></tr></thead><tbody>{payments.map((p) => <tr key={p.id} className="border-t border-border"><td className="p-3">{p.payment_date}</td><td className="p-3 font-semibold">{p.payment_method}</td><td className="p-3">₹{Number(p.amount).toLocaleString()}</td><td className="p-3 text-brand">₹{Number(p.paid_amount).toLocaleString()}</td><td className="p-3 text-red-700">₹{Number(p.due_amount).toLocaleString()}</td></tr>)}</tbody></table></Card>
            </section>
          );
        }
    """,
    "Frontend/app/(app)/notifications/page.tsx": """
        "use client";

        import { useEffect, useState } from "react";
        import { api } from "@/lib/api";
        import type { Notification } from "@/lib/types";
        import { Card } from "@/components/ui";

        export default function NotificationsPage() {
          const [rows, setRows] = useState<Notification[]>([]);
          useEffect(() => { api<Notification[]>("/notifications").then(setRows).catch(console.error); }, []);
          return (
            <section>
              <h1 className="text-2xl font-bold">Notifications</h1>
              <p className="mb-5 text-sm text-muted">In-app notification queue with provider-ready channels.</p>
              <div className="grid gap-3">{rows.map((n) => <Card key={n.id} className="p-4"><div className="flex flex-wrap items-center justify-between gap-2"><div className="font-bold">{n.title}</div><span className="rounded-full bg-slate-100 px-2 py-1 text-xs font-bold text-muted">{n.channel} · {n.status}</span></div><p className="mt-2 text-sm text-muted">{n.message}</p></Card>)}</div>
            </section>
          );
        }
    """,
    "Frontend/app/(app)/reports/page.tsx": """
        "use client";

        import { useEffect, useState } from "react";
        import { BarChart3 } from "lucide-react";
        import { api } from "@/lib/api";
        import { Card } from "@/components/ui";

        type Report = { summary: Record<string, number>; recommendations: string[] };

        export default function ReportsPage() {
          const [report, setReport] = useState<Report | null>(null);
          useEffect(() => { api<Report>("/reports/business-overview").then(setReport).catch(console.error); }, []);
          return (
            <section>
              <h1 className="text-2xl font-bold">Reports</h1>
              <p className="mb-5 text-sm text-muted">Operational insights for renewals, inactivity, and revenue.</p>
              <Card className="p-5"><BarChart3 className="mb-4 text-brand" /><div className="grid gap-3 sm:grid-cols-3">{Object.entries(report?.summary || {}).map(([k, v]) => <div key={k} className="rounded-md border border-border p-3"><div className="text-xs font-bold uppercase text-muted">{k.replaceAll("_", " ")}</div><div className="mt-1 text-xl font-bold">{v}</div></div>)}</div></Card>
              <Card className="mt-4 p-5"><h2 className="font-bold">Recommended actions</h2><ul className="mt-3 list-disc space-y-2 pl-5 text-sm text-muted">{(report?.recommendations || []).map((item) => <li key={item}>{item}</li>)}</ul></Card>
            </section>
          );
        }
    """,
}


def database_files() -> None:
    write("Database/schema.sql", """
        CREATE EXTENSION IF NOT EXISTS pgcrypto;

        CREATE TABLE IF NOT EXISTS gyms (
          id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
          name VARCHAR(160) NOT NULL,
          owner_name VARCHAR(120) NOT NULL,
          email VARCHAR(180) UNIQUE NOT NULL,
          mobile VARCHAR(30) NOT NULL,
          address TEXT,
          status VARCHAR(30) NOT NULL DEFAULT 'active',
          created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
          updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE IF NOT EXISTS roles (
          id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
          name VARCHAR(50) UNIQUE NOT NULL,
          description TEXT
        );

        CREATE TABLE IF NOT EXISTS users (
          id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
          gym_id UUID REFERENCES gyms(id),
          role_id UUID NOT NULL REFERENCES roles(id),
          name VARCHAR(120) NOT NULL,
          email VARCHAR(180) UNIQUE NOT NULL,
          password_hash VARCHAR(220) NOT NULL,
          is_active BOOLEAN NOT NULL DEFAULT true,
          created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
          updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE IF NOT EXISTS members (
          id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
          gym_id UUID NOT NULL REFERENCES gyms(id),
          user_id UUID REFERENCES users(id),
          name VARCHAR(140) NOT NULL,
          mobile_number VARCHAR(30) NOT NULL,
          email VARCHAR(180),
          address TEXT,
          emergency_contact VARCHAR(80),
          join_date DATE NOT NULL,
          status VARCHAR(30) NOT NULL DEFAULT 'active',
          qr_token VARCHAR(80) UNIQUE NOT NULL DEFAULT gen_random_uuid()::text,
          created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
          updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE IF NOT EXISTS membership_plans (
          id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
          gym_id UUID NOT NULL REFERENCES gyms(id),
          name VARCHAR(80) NOT NULL CHECK (name IN ('Monthly','Quarterly','Half Yearly','Annual')),
          duration_months INTEGER NOT NULL,
          price NUMERIC(10,2) NOT NULL,
          is_active BOOLEAN NOT NULL DEFAULT true,
          created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
          updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE IF NOT EXISTS memberships (
          id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
          gym_id UUID NOT NULL REFERENCES gyms(id),
          member_id UUID NOT NULL REFERENCES members(id),
          plan_id UUID NOT NULL REFERENCES membership_plans(id),
          start_date DATE NOT NULL,
          expiry_date DATE NOT NULL,
          status VARCHAR(30) NOT NULL DEFAULT 'active',
          created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
          updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE IF NOT EXISTS attendance_records (
          id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
          gym_id UUID NOT NULL REFERENCES gyms(id),
          member_id UUID NOT NULL REFERENCES members(id),
          check_in_time TIMESTAMPTZ NOT NULL,
          check_out_time TIMESTAMPTZ,
          duration_minutes INTEGER,
          source_type VARCHAR(40) NOT NULL DEFAULT 'qr_code',
          created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
          updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE IF NOT EXISTS invoices (
          id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
          gym_id UUID NOT NULL REFERENCES gyms(id),
          member_id UUID NOT NULL REFERENCES members(id),
          invoice_number VARCHAR(60) UNIQUE NOT NULL,
          amount NUMERIC(10,2) NOT NULL,
          due_amount NUMERIC(10,2) NOT NULL,
          status VARCHAR(30) NOT NULL DEFAULT 'pending',
          created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
          updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE IF NOT EXISTS payments (
          id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
          gym_id UUID NOT NULL REFERENCES gyms(id),
          member_id UUID NOT NULL REFERENCES members(id),
          invoice_id UUID REFERENCES invoices(id),
          amount NUMERIC(10,2) NOT NULL,
          paid_amount NUMERIC(10,2) NOT NULL,
          due_amount NUMERIC(10,2) NOT NULL,
          payment_date DATE NOT NULL,
          payment_method VARCHAR(40) NOT NULL,
          note TEXT,
          created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
          updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE IF NOT EXISTS notifications (
          id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
          gym_id UUID NOT NULL REFERENCES gyms(id),
          member_id UUID REFERENCES members(id),
          channel VARCHAR(40) NOT NULL DEFAULT 'in_app',
          notification_type VARCHAR(60) NOT NULL,
          title VARCHAR(160) NOT NULL,
          message TEXT NOT NULL,
          status VARCHAR(30) NOT NULL DEFAULT 'pending',
          scheduled_for TIMESTAMPTZ,
          created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
          updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
          id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
          gym_id UUID REFERENCES gyms(id),
          actor_user_id UUID REFERENCES users(id),
          action VARCHAR(120) NOT NULL,
          entity_type VARCHAR(80) NOT NULL,
          entity_id UUID,
          created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE INDEX IF NOT EXISTS ix_users_gym_id ON users(gym_id);
        CREATE INDEX IF NOT EXISTS ix_members_gym_search ON members(gym_id, name, mobile_number, email);
        CREATE INDEX IF NOT EXISTS ix_memberships_gym_expiry ON memberships(gym_id, expiry_date, status);
        CREATE INDEX IF NOT EXISTS ix_attendance_gym_checkin ON attendance_records(gym_id, check_in_time);
        CREATE INDEX IF NOT EXISTS ix_payments_gym_date ON payments(gym_id, payment_date);
        CREATE INDEX IF NOT EXISTS ix_notifications_gym_member ON notifications(gym_id, member_id);
    """)
    write("Database/seed.sql", """
        INSERT INTO roles (name, description) VALUES
          ('super_admin', 'Platform administrator'),
          ('gym_owner', 'Gym owner'),
          ('receptionist', 'Front desk operator'),
          ('trainer', 'Trainer'),
          ('member', 'Gym member')
        ON CONFLICT (name) DO NOTHING;
    """)
    write("Database/migrations/README.md", """
        # Migrations

        The MVP ships with `Database/schema.sql` for Docker initialization and SQLAlchemy models for application-managed local development.

        Production should use Alembic migration revisions generated from the SQLAlchemy models before the first hosted deployment.
    """)


def docs_and_diagrams() -> None:
    docs = [
        ("01_Problem_Statement", "Problem Statement", "Gym owners still run attendance, renewals, payments, and member follow-up through paper registers, WhatsApp, and spreadsheets. This creates missed renewals, unclear inactive-member visibility, messy payment records, and no reliable operating dashboard."),
        ("02_Project_Vision", "Project Vision", "GymFlow becomes the operating system for small and mid-market gyms: one workspace for members, attendance, memberships, payments, notifications, reporting, and future AI-assisted coaching workflows."),
        ("03_Business_Requirements", "Business Requirements", "The MVP must support multi-tenant gym operations, secure role-based access, member lifecycle management, QR attendance, manual payment tracking, renewal reminders, inactive member reporting, and owner dashboards."),
        ("04_SRS_Document", "Software Requirements Specification", "The system is a SaaS application with a Next.js frontend, FastAPI backend, PostgreSQL database, JWT authentication, and Docker deployment. The software exposes API-first workflows for every core feature."),
        ("05_Functional_Requirements", "Functional Requirements", "Users can authenticate, manage members, configure membership plans, assign memberships, record QR check-ins/check-outs, capture payments, view notifications, and inspect reports."),
        ("06_Non_Functional_Requirements", "Non Functional Requirements", "The MVP must be maintainable, modular, tenant-aware, responsive, auditable, secure by default, and ready for horizontal scale through stateless API services and PostgreSQL indexing."),
        ("07_User_Stories", "User Stories", "As an owner, I need a dashboard so I can see revenue, attendance, renewals, and inactive members. As a receptionist, I need fast member lookup and QR attendance. As a trainer, I need member visibility. As a member, I need renewal and payment clarity."),
        ("08_Use_Cases", "Use Cases", "Core use cases include login, create member, update membership, QR check-in, QR check-out, record payment, generate notification, view dashboard, and inspect reports."),
        ("09_Database_Design", "Database Design", "The database is multi-tenant. Tenant-scoped tables include gym_id. Core entities are gyms, roles, users, members, membership plans, memberships, attendance records, invoices, payments, notifications, and audit logs."),
        ("10_API_Documentation", "API Documentation", "The API is versioned under /api/v1 and includes auth, gyms, users, members, membership-plans, memberships, attendance, payments, invoices, notifications, dashboard, and reports endpoints. FastAPI OpenAPI docs are available at /docs."),
        ("11_System_Architecture", "System Architecture", "The architecture separates presentation, API, service, repository, and database layers. Attendance and notifications use adapter-ready designs so QR, biometrics, RFID, email, SMS, WhatsApp, and push can be added incrementally."),
        ("12_Scaling_Strategy", "Scaling Strategy", "Scale through tenant-aware indexing, stateless backend replicas, managed PostgreSQL, background workers for notifications and reports, CDN-hosted frontend assets, observability, and strict tenant isolation tests."),
        ("13_Deployment_Guide", "Deployment Guide", "Use Docker Compose locally. For production, deploy Next.js and FastAPI as separate services, attach managed PostgreSQL, configure secure JWT secrets, enable HTTPS, run migrations, seed roles, and monitor health endpoints."),
        ("14_Testing_Strategy", "Testing Strategy", "Test backend services, repositories, API contracts, RBAC, tenant isolation, expiry detection, payment calculations, frontend rendering, critical workflows, Docker boot, and generated documentation artifacts."),
        ("15_MVP_Roadmap", "MVP Roadmap", "Phase 1 delivers the current SaaS MVP. Phase 2 adds invoices, richer reports, background notification jobs, and payment gateway readiness. Phase 3 adds biometric attendance, WhatsApp automation, AI recommendations, and multi-branch controls."),
    ]
    for filename, title, summary in docs:
        md = f"""# {title}

## Purpose

{summary}

## MVP Decisions

- Multi-tenant architecture centered on gyms.
- JWT authentication with role-based permissions.
- Repository and service layers for clean boundaries.
- Manual payment tracking for the first release.
- Internal notification queue with provider-ready channel design.

## Acceptance Criteria

- The feature or document is usable by a startup team.
- The implementation supports future scale without rewriting the core.
- The artifacts are clear enough for engineering, product, and business stakeholders.
"""
        write(f"Project-Documentation/{filename}.md", md)
        create_pdf(
            f"Project-Documentation/{filename}.pdf",
            title,
            [
                ("Purpose", summary),
                ("MVP Decisions", "Multi-tenant architecture, JWT authentication, RBAC, clean service and repository layers, manual payment tracking, and notification-provider readiness."),
                ("Acceptance Criteria", "The artifact supports engineering execution, stakeholder review, investor conversations, and future scaling decisions."),
            ],
        )

    diagrams = {
        "01_ER_Diagram": ["Gyms", "Users", "Roles", "Members", "Memberships", "Payments", "Attendance", "Notifications", "Audit Logs"],
        "02_System_Architecture_Diagram": ["Next.js Frontend", "FastAPI API", "Service Layer", "Repository Layer", "PostgreSQL", "Notification Adapters", "Attendance Adapters", "Docker"],
        "03_High_Level_Design_Diagram": ["Auth", "Dashboard", "Members", "Memberships", "Attendance", "Payments", "Reports", "Notifications"],
        "04_Low_Level_Design_Diagram": ["Routers", "Schemas", "Services", "Repositories", "Models", "Database Session", "RBAC Dependencies", "JWT Security"],
        "05_User_Flow_Diagram": ["Login", "Dashboard", "Search Member", "Check Attendance", "Record Payment", "Send Reminder", "View Reports"],
        "06_Database_Relationship_Diagram": ["Gym", "User", "Role", "Member", "Plan", "Membership", "Payment", "Invoice", "Notification"],
        "07_API_Flow_Diagram": ["Client", "JWT", "Router", "Dependency", "Service", "Repository", "Database", "Response"],
        "08_Authentication_Flow_Diagram": ["Login Form", "Auth API", "Password Verify", "JWT Issue", "Local Storage", "Protected Route", "RBAC Check"],
    }
    for name, boxes in diagrams.items():
        links = [(i, i + 1) for i in range(len(boxes) - 1)]
        write(f"Diagrams/{name}.mmd", "flowchart TD\n" + "\n".join(f"  N{i}[{box}]" for i, box in enumerate(boxes)) + "\n" + "\n".join(f"  N{a} --> N{b}" for a, b in links))
        create_diagram_png(f"Diagrams/{name}.png", name.replace("_", " "), boxes, links)


def main() -> None:
    for path, content in FILES.items():
        write(path, content)
    for path, content in FRONTEND_FILES.items():
        write(path, content)
    database_files()
    docs_and_diagrams()
    (ROOT / "Docker").mkdir(exist_ok=True)
    write("Docker/README.md", "Docker assets are defined at the service roots and composed by the repository-level `docker-compose.yml`.\n")


if __name__ == "__main__":
    main()
