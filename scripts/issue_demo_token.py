"""Issue a short-lived developer token for the synthetic local dataset."""

import argparse

from backend.auth.tokens import issue, signing_key


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("subject")
    parser.add_argument("--minutes", type=int, default=15)
    args = parser.parse_args()
    print(issue(args.subject, signing_key(), args.minutes))


if __name__ == "__main__":
    main()
