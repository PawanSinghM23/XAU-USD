"""Local password accounts and revocable, expiring bearer sessions."""
import hashlib
import hmac
import re
import secrets
import time

from sqlalchemy import text
from src.database_manager import DashboardSession, DashboardUser, db_manager

TTL_SECONDS = 3600
PREFIX = "xau_session."
ROLES = ("operator","analyst","viewer")


def verifier(password,salt):
    return hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=2**15,r=8,p=1,maxmem=64*1024**2,dklen=32).hex()


def set_password(name,role,password):
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,36}",name) or role not in ROLES or not 14<=len(password)<=128:
        raise ValueError("Require a valid username, role, and a password of 14–128 characters")
    salt=secrets.token_hex(16)
    hashed=verifier(password,salt)
    with db_manager.get_session() as db:
        db.execute(text("BEGIN IMMEDIATE"))
        db.merge(DashboardUser(name=name,role=role,salt=salt,verifier=hashed))
        db.query(DashboardSession).filter_by(owner=name).delete()


def login(name,password):
    with db_manager.get_session() as db:
        db.execute(text("BEGIN IMMEDIATE"))
        user=db.get(DashboardUser,name)
        candidate=verifier(password,user.salt if user else "00"*16)
        if not hmac.compare_digest(candidate,user.verifier if user else "00"*32) or user is None:
            return None
        now=int(time.time())
        db.query(DashboardSession).filter(DashboardSession.expires<=now).delete()
        token=PREFIX+secrets.token_urlsafe(32)
        db.add(DashboardSession(digest=digest(token),owner=name,expires=now+TTL_SECONDS))
        return token


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def resolve(token):
    with db_manager.get_session() as db:
        session=db.get(DashboardSession,digest(token))
        if session and session.expires>time.time():
            user=db.get(DashboardUser,session.owner)
            if user and user.role in ROLES:return user.name,user.role


def revoke(token):
    with db_manager.get_session() as db:
        db.query(DashboardSession).filter_by(digest=digest(token)).delete()
