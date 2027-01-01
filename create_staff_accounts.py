#!/usr/bin/env python
"""One-time utility to create the initial five staff accounts.

Usage:
    python create_staff_accounts.py

Passwords are read from environment variables so they are never hard-coded.
Set the env vars before running, e.g. (Linux/macOS):

    export STAFF_PASS_NAVEEN="YourSecurePass1!"
    export STAFF_PASS_ARUN="YourSecurePass2!"
    export STAFF_PASS_AKASH="YourSecurePass3!"
    export STAFF_PASS_TOUFEEQ="YourSecurePass4!"
    export STAFF_PASS_STAFF5="YourSecurePass5!"
    python create_staff_accounts.py

On Windows CMD:
    set STAFF_PASS_NAVEEN=YourSecurePass1!
    set STAFF_PASS_ARUN=YourSecurePass2!
    ...
    python create_staff_accounts.py

If an environment variable is not set the script will prompt interactively
for that password (input is hidden). Re-running does not overwrite existing
accounts unless --overwrite is passed.
"""

import getpass
import os
import sys

# Ensure project root is importable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils.staff_auth import create_account, account_exists

STAFF_MEMBERS = [
    {
        "username":  "naveen.kumar",
        "full_name": "Naveen Kumar",
        "role":      "Medical Staff",
        "env_var":   "STAFF_PASS_NAVEEN",
    },
    {
        "username":  "arun.kumar",
        "full_name": "Arun Kumar",
        "role":      "Medical Staff",
        "env_var":   "STAFF_PASS_ARUN",
    },
    {
        "username":  "akash.kurbar",
        "full_name": "Akash Kurbar",
        "role":      "Medical Staff",
        "env_var":   "STAFF_PASS_AKASH",
    },
    {
        "username":  "mohammed.toufeeq",
        "full_name": "Mohammed Toufeeq",
        "role":      "Medical Staff",
        "env_var":   "STAFF_PASS_TOUFEEQ",
    },
    {
        "username":  "staff.member5",
        "full_name": "Staff Member 5",
        "role":      "Medical Staff",
        "env_var":   "STAFF_PASS_STAFF5",
    },
]


def main():
    overwrite = "--overwrite" in sys.argv
    print("=" * 60)
    print("  CKD Detection — Staff Account Setup")
    print("=" * 60)

    for staff in STAFF_MEMBERS:
        username = staff["username"]
        if account_exists(username) and not overwrite:
            print(f"  [SKIP]   {username} already exists.")
            continue

        password = os.environ.get(staff["env_var"], "")
        if not password:
            print(f"\n  Creating account: {staff['full_name']} ({username})")
            while True:
                password = getpass.getpass(f"  Enter password for {username}: ")
                confirm  = getpass.getpass(f"  Confirm password: ")
                if password != confirm:
                    print("  Passwords do not match. Try again.")
                elif len(password) < 8:
                    print("  Password must be at least 8 characters.")
                else:
                    break

        ok, msg = create_account(
            username=username,
            full_name=staff["full_name"],
            plain_password=password,
            role=staff["role"],
        )
        status = "[OK]   " if ok else "[FAIL] "
        print(f"  {status} {username}: {msg}")

    print("\n  Done. You can now log in at /login")
    print("=" * 60)


if __name__ == "__main__":
    main()
