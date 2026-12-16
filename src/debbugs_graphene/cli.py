"""Command-line entry point for executing a GraphQL query."""

import argparse
import json
from collections.abc import Sequence

from .client import DebbugsClient
from .graphene.schema import schema


def cli(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", help="GraphQL document to execute")
    parser.add_argument("--endpoint", help="Debbugs SOAP endpoint for bug lookups")
    parser.add_argument("--variables", help="GraphQL variables as a JSON object")
    args = parser.parse_args(argv)
    if args.query is None:
        if args.endpoint is not None or args.variables is not None:
            parser.error("--endpoint and --variables require --query")
        print("hello world")
        return 0

    variables = None
    if args.variables is not None:
        try:
            variables = json.loads(args.variables)
        except json.JSONDecodeError:
            parser.error("--variables must be a JSON object")
        if not isinstance(variables, dict):
            parser.error("--variables must be a JSON object")

    context = (
        {"client": DebbugsClient(args.endpoint)} if args.endpoint is not None else None
    )
    result = schema.execute(
        args.query, variable_values=variables, context_value=context
    )
    print(json.dumps(result.formatted, ensure_ascii=False))
    return 1 if result.errors else 0


if __name__ == "__main__":
    raise SystemExit(cli())
