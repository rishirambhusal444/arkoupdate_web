"""Create or promote the first local Super Admin account interactively."""
import getpass
import sys

from sqlalchemy import select

from .main import User, create_app, password_hash


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -m news_api.bootstrap_admin <email>")
    email = sys.argv[1].strip().lower()
    if "@" not in email:
        raise SystemExit("Enter a valid email address")
    password = getpass.getpass("Super Admin password (min 12 characters): ")
    if len(password) < 12:
        raise SystemExit("Password must be at least 12 characters")
    confirmation = getpass.getpass("Confirm password: ")
    if password != confirmation:
        raise SystemExit("Passwords do not match")

    app = create_app()
    with app.state.sessions() as session:
        if session.scalar(select(User.id).where(User.role == "super_admin")):
            raise SystemExit("A Super Admin already exists; bootstrap is one-time only")
        user = session.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(email=email, password=password_hash(password), role="super_admin", verified=True, active=True)
            session.add(user)
        else:
            user.password = password_hash(password)
            user.role, user.verified, user.active = "super_admin", True, True
        session.commit()
    print(f"Super Admin account ready for {email}.")


if __name__ == "__main__":
    main()
