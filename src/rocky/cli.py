"""Entry point: discovers commands in rocky.commands and dispatches to them.

A command module defines NAME, HELP, optional ALIASES, add_arguments(parser) and run(args).
"""

from __future__ import annotations

import argparse
import importlib
import pkgutil
import sys
from collections.abc import Sequence

from rocky import __version__, commands
from rocky.util import RockyError


def _load_commands():
    for module in pkgutil.iter_modules(commands.__path__):
        yield importlib.import_module(f"{commands.__name__}.{module.name}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="rocky", description="rocky — your dev assistant")
    parser.add_argument("--version", action="version", version=f"rocky {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="<command>")
    for module in sorted(_load_commands(), key=lambda m: m.NAME):
        cmd = sub.add_parser(
            module.NAME,
            aliases=list(getattr(module, "ALIASES", ())),
            help=module.HELP,
            description=module.HELP,
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )
        module.add_arguments(cmd)
        cmd.set_defaults(handler=module.run)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["help"]:  # `rocky help [command]`
        argv = [*argv[1:2], "--help"]
    parser = build_parser()
    args = parser.parse_args(argv)
    handler = getattr(args, "handler", None)
    if handler is None:
        parser.print_help()
        return 0
    try:
        return handler(args) or 0
    except RockyError as exc:
        print(f"rocky: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
