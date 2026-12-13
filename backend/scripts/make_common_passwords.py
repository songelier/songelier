"""Make the list of common passwords that the app refuses, from SecLists.

    uv run scripts/make_common_passwords.py

The source is a list of the million passwords found most often in leaks, from
https://github.com/danielmiessler/SecLists (MIT licence, Copyright (c) 2018
Daniel Miessler). Of these it keeps, in lower case, those as long as a password
must be, and the words among the more common ones, which people put a year
behind. Email addresses are left out.
"""

import gzip
import urllib.request

from songelier.people.passwords import COMMON_PASSWORDS, MAX_ENDING, MIN_LENGTH

COMMIT = "91d72945791b7f544a88b0a2a96f702fcc9abe79"
SOURCE = (
    f"https://raw.githubusercontent.com/danielmiessler/SecLists/{COMMIT}"
    "/Passwords/Common-Credentials/Pwdb_top-1000000.txt"
)
COMMON_WORDS = 100_000  # how far down the list to look for words


def main() -> None:
    with urllib.request.urlopen(SOURCE) as answer:
        lines = answer.read().decode(errors="ignore").splitlines()
    whole = {p.lower() for p in lines if len(p) >= MIN_LENGTH and p.isprintable()}
    words = {
        p.lower()
        for p in lines[:COMMON_WORDS]
        if p.isalpha() and len(p) >= MIN_LENGTH - MAX_ENDING
    }
    kept = sorted(p for p in whole | words if "@" not in p)
    text = "\n" + "\n".join(kept) + "\n"
    # Without the time, so that the same list makes the same file.
    COMMON_PASSWORDS.write_bytes(gzip.compress(text.encode(), 9, mtime=0))
    print(f"{len(kept)} passwords, {COMMON_PASSWORDS.stat().st_size} bytes")


if __name__ == "__main__":
    main()
