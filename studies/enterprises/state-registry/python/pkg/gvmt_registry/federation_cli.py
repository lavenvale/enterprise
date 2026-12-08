"""Local read-only federation interface, separate from collection commands."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict

from .federation import KINDS, Entity, Federation, FederationError, Filters


def build_parser():
    parser = argparse.ArgumentParser(prog="gvmt-registry-query", description=__doc__)
    parser.add_argument("--catalog", required=True, help="local catalog.sqlite (shards are relative to this file)")
    mode = parser.add_subparsers(dest="mode", required=True)
    search = mode.add_parser("search", help="list paginated publisher rows")
    search.add_argument("--state")
    search.add_argument("--source")
    search.add_argument("--revision")
    search.add_argument("--kind", choices=KINDS[:-1], default="registration")
    search.add_argument("--identifier", help="exact publisher identifier; does not unify sources")
    search.add_argument("--name-prefix", help="case-sensitive literal prefix")
    search.add_argument("--limit", type=int, default=100)
    search.add_argument("--cursor")
    traverse = mode.add_parser("traverse", help="follow reviewed, indexed relationship evidence")
    traverse.add_argument("--state", required=True)
    traverse.add_argument("--source", required=True)
    traverse.add_argument("--identifier", required=True)
    traverse.add_argument("--revision")
    traverse.add_argument("--max-hops", type=int, default=1)
    traverse.add_argument("--max-edges", type=int, default=100)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        db = Federation(args.catalog)
        if args.mode == "search":
            filters = Filters(args.state, args.source, args.revision, args.kind, args.identifier, args.name_prefix)
            result = db.page(filters, limit=args.limit, cursor=args.cursor)
        else:
            entity = Entity(args.state, args.source, args.identifier)
            result = db.traverse(entity, revision=args.revision, max_hops=args.max_hops, max_edges=args.max_edges)
        print(json.dumps({**asdict(result), "coverage": result.coverage}, ensure_ascii=True, sort_keys=True, allow_nan=False))
        return 0
    except FederationError as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
