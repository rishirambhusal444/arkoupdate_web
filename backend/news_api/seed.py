"""Explicit local demo setup: python -m news_api.seed. Never runs on API startup."""
import json
import os
import secrets
import time
from pathlib import Path
from sqlalchemy import select
from .main import Article, ReporterProfile, User, create_app, password_hash


def main():
    if os.getenv("NEWS_ENV", "development") != "development":
        raise SystemExit("Demo seeding is permitted only in development")
    app = create_app()
    accounts = []
    with app.state.sessions() as s:
        if s.scalar(select(User).limit(1)):
            raise SystemExit("Database already has users; leaving it unchanged")
        for role in ("reporter", "editor", "senior_editor", "super_admin"):
            password = secrets.token_urlsafe(15)
            email = f"{role}@demo.local"
            u = User(email=email, password=password_hash(password), role=role, verified=True)
            s.add(u)
            accounts.append({"email": email, "password": password, "role": role})
        s.flush()
        reporter = s.scalar(select(User).where(User.role == "reporter"))
        s.add(ReporterProfile(user_id=reporter.id, display_name="Demo Reporter", district="Kathmandu",
                              organization="Arko Update demo newsroom"))
        samples = [
            ("DOTM: a transport notice example", "Transport", "Kathmandu", 4,
             "This fictional example shows how driving licence and DOTM updates will appear in your news feed."),
            ("Your ward, your daily updates", "Community", "Kathmandu", 3,
             "A sample local update demonstrates verified contributor attribution and the editorial publication workflow."),
            ("A closer look at community learning", "Education", "Lalitpur", 2,
             "This sample education story helps test your interests and local news selection. It is not a real announcement."),
        ]
        for title, category, district, importance, summary in samples:
            s.add(Article(author_id=reporter.id, title=title, summary=summary,
                          body=summary + "\n\nDEMO CONTENT — This story is fictional and exists only to test Arko Update. Swipe right to read details, or swipe left to search published stories. Real submissions must be reviewed before publication.",
                          district=district, ward="1", category=category, source="Arko Update demo newsroom",
                          event_time="Demonstration only", status="published", importance=importance,
                          published_at=int(time.time()), is_demo=True))
        s.commit()
    path = Path(".data/demo-accounts.json")
    path.write_text(json.dumps(accounts, indent=2), encoding="utf-8")
    print(f"Created three fictional stories. Local demo credentials: {path.resolve()}")


if __name__ == "__main__":
    main()
