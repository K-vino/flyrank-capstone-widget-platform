"""Idempotent seed script for local demo & evaluator walkthrough."""
from datetime import timedelta
import logging

from app.database import SessionLocal
from app.models import BackgroundJob, Submission, User, Widget, utcnow
from app.security import hash_password

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("flyrank.seed")


def seed() -> None:
    db = SessionLocal()
    try:
        demo_email = "demo@flyrank.local"
        user = db.query(User).filter(User.email == demo_email).first()
        if user is None:
            user = User(
                email=demo_email,
                password_hash=hash_password("FlyRankDemo123!"),
                full_name="Alex Rivera",
                company_name="FlyRank Demo Corp",
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            logger.info("Created demo user: %s", demo_email)
        else:
            logger.info("Demo user already exists: %s", demo_email)

        demo_widgets = [
            {
                "public_id": "wgt_demo_signup",
                "name": "Newsletter Signup Bar",
                "widget_type": "signup_form",
                "title": "Join 5,000+ Growth Teams",
                "description": "Get weekly actionable SEO and conversion benchmarks in your inbox.",
                "button_text": "Subscribe Free",
                "fields_schema": [
                    {"name": "name", "label": "Full Name", "type": "text", "required": True, "placeholder": "Taylor Morgan"},
                    {"name": "email", "label": "Work Email", "type": "email", "required": True, "placeholder": "taylor@acme.io"},
                ],
                "display_options": {"accent_color": "#10b981", "position": "inline", "trigger_delay_seconds": 0, "theme": "light"},
                "notification_email": "leads@flyrank.local",
            },
            {
                "public_id": "wgt_demo_contact",
                "name": "Enterprise Contact Card",
                "widget_type": "contact_form",
                "title": "Talk to Product Engineering",
                "description": "Tell us about your stack and we will reply within one business day.",
                "button_text": "Send Message",
                "fields_schema": [
                    {"name": "name", "label": "Name", "type": "text", "required": True, "placeholder": "Jordan Lee"},
                    {"name": "email", "label": "Email", "type": "email", "required": True, "placeholder": "jordan@company.com"},
                    {"name": "message", "label": "Message", "type": "textarea", "required": True, "placeholder": "How can we help?"},
                ],
                "display_options": {"accent_color": "#3b82f6", "position": "inline", "trigger_delay_seconds": 0, "theme": "light"},
                "notification_email": "sales@flyrank.local",
            },
            {
                "public_id": "wgt_demo_popover",
                "name": "Product Launch Popover",
                "widget_type": "cta_popover",
                "title": "Get Early Access to v2",
                "description": "Drop your email for instant sandbox credentials.",
                "button_text": "Request Access",
                "fields_schema": [
                    {"name": "email", "label": "Work Email", "type": "email", "required": True, "placeholder": "founder@startup.dev"},
                ],
                "display_options": {"accent_color": "#8b5cf6", "position": "bottom-right", "trigger_delay_seconds": 1, "theme": "dark"},
                "notification_email": "product@flyrank.local",
            },
        ]

        widgets_by_pid: dict[str, Widget] = {}
        for spec in demo_widgets:
            widget = db.query(Widget).filter(Widget.public_id == spec["public_id"]).first()
            if widget is None:
                widget = Widget(
                    public_id=spec["public_id"],
                    owner_id=user.id,
                    name=spec["name"],
                    widget_type=spec["widget_type"],
                    title=spec["title"],
                    description=spec["description"],
                    button_text=spec["button_text"],
                    fields_schema=spec["fields_schema"],
                    display_options=spec["display_options"],
                    allowed_origins=["*"],
                    notification_email=spec["notification_email"],
                    is_active=True,
                    config_version=1,
                )
                db.add(widget)
                db.commit()
                db.refresh(widget)
                logger.info("Created demo widget: %s", widget.public_id)
            widgets_by_pid[spec["public_id"]] = widget

        # Seed sample submissions only if none exist yet for demo user
        existing_subs = db.query(Submission).filter(Submission.owner_id == user.id).count()
        if existing_subs == 0:
            now = utcnow()
            samples = [
                ("wgt_demo_signup", {"name": "Priya Sharma", "email": "priya@cloudscale.in"}, "India", "IN", "Karnataka", "Bengaluru", "ip-api", 3),
                ("wgt_demo_signup", {"name": "Liam Chen", "email": "liam@northstar.us"}, "United States", "US", "California", "San Francisco", "ip-api", 2),
                ("wgt_demo_contact", {"name": "Hannah Weber", "email": "hannah@berlinlabs.de", "message": "Interested in high-volume embed caching."}, "Germany", "DE", "Berlin", "Berlin", "ipapi.co", 1),
                ("wgt_demo_popover", {"email": "carlos@andes.cl"}, "Chile", "CL", "Santiago Metropolitan", "Santiago", "ip-api", 0),
            ]
            for idx, (pid, data, country, code, region, city, provider, days_ago) in enumerate(samples):
                w = widgets_by_pid[pid]
                sub = Submission(
                    widget_id=w.id,
                    owner_id=user.id,
                    payload=data,
                    visitor_ip=f"203.0.113.{10 + idx}",
                    user_agent="Mozilla/5.0 (Demo Seed)",
                    page_url="http://localhost:5500/",
                    geo_country=country,
                    geo_country_code=code,
                    geo_region=region,
                    geo_city=city,
                    geo_provider=provider,
                    geo_status="enriched",
                    created_at=now - timedelta(days=days_ago),
                )
                db.add(sub)
                db.flush()

                job = BackgroundJob(
                    tenant_id=user.id,
                    widget_id=w.id,
                    submission_id=sub.id,
                    job_type="send_confirmation_email",
                    job_key=f"email:{sub.id}",
                    payload={"recipient": data["email"], "widget_name": w.name},
                    status="succeeded",
                    attempts=1,
                    max_attempts=3,
                    next_run_at=now,
                )
                db.add(job)
            db.commit()
            logger.info("Seeded %d demo submissions", len(samples))
    finally:
        db.close()


if __name__ == "__main__":
    seed()
