"""Provision or rotate one local password account; changing it revokes its sessions."""
import argparse
from getpass import getpass

def main():
    from src.operator_sessions import ROLES, db_manager, set_password
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("role",choices=ROLES)
    args=parser.parse_args()
    if db_manager.engine.url.database in (None,":memory:"):
        parser.error("Select the persistent operator journal (set RESEARCH_DASHBOARD=1 for BACKTEST)")
    first=getpass("New password: ")
    if first!=getpass("Repeat password: "):parser.error("Passwords differ")
    db_manager.create_tables()
    set_password(args.name,args.role,first)

if __name__=="__main__":
    main()
