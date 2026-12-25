import argparse

from . import __version__


def main() -> int:
    parser = argparse.ArgumentParser(prog="{{package}}", description="{{summary}}")
    parser.add_argument("--version", action="version", version=__version__)
    parser.parse_args()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
