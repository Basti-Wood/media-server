import argparse
import getpass
import re

from sqlalchemy import select

from .auth import PASSWORDS
from .db import SessionLocal
from .models import Settings, User


def main():
    parser = argparse.ArgumentParser(description="Ersten BastiMedia-Admin anlegen")
    parser.add_argument("--username", default="admin")
    args = parser.parse_args()
    username = args.username.strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{2,79}", username):
        parser.error("Benutzername mit 3 bis 80 Buchstaben, Ziffern, Punkten, Strichen oder Unterstrichen eingeben.")
    password = getpass.getpass("Neues Admin-Passwort: ")
    if not 12 <= len(password) <= 256:
        parser.error("Das Passwort muss 12 bis 256 Zeichen haben.")
    if password != getpass.getpass("Passwort wiederholen: "):
        parser.error("Die Passwörter stimmen nicht überein.")

    with SessionLocal.begin() as db:
        db.execute(select(Settings.id).where(Settings.id == 1).with_for_update()).scalar_one()
        if db.scalar(select(User.id).where(User.role == "admin", User.status == "active")):
            parser.error("Ein aktiver Admin besteht bereits. Weitere Admins werden im Dashboard ernannt.")
        if db.scalar(select(User.id).where(User.username == username)):
            parser.error("Der Benutzername ist bereits vergeben.")
        db.add(User(username=username, name=username, password_hash=PASSWORDS.hash(password), role="admin", status="active"))
    print(f"Admin {username} erstellt.")


if __name__ == "__main__":
    main()
