<p align="center"><img src="docs/assets/banner.png" alt="debbugs-graphene: An early GraphQL API prototype for Debbugs bug reports, built with Graphene" width="880"></p>
<p align="center"><strong>An early GraphQL API prototype for Debbugs bug reports, built with Graphene</strong></p>
<p align="center"><a href="https://github.com/conao3/python-debbugs-graphene/actions/workflows/ci.yml"><img src="https://github.com/conao3/python-debbugs-graphene/actions/workflows/ci.yml/badge.svg?branch=master" alt="CI"></a> <a href="https://github.com/conao3/python-debbugs-graphene/stargazers"><img src="https://img.shields.io/github/stars/conao3/python-debbugs-graphene?style=flat" alt="GitHub stars"></a></p>
<p align="center"><a href="#installation">Installation</a> | <a href="#usage">Usage</a> | <a href="#license">License</a></p>
<h1>debbugs-graphene</h1>

A GraphQL interface for the Debian Bug Tracking System (Debbugs) built with Python and Graphene.

## Overview

debbugs-graphene provides a modern GraphQL API layer on top of the Debbugs SOAP interface. It enables developers to query bug information from Debian-based bug tracking systems (such as bugs.debian.org and debbugs.gnu.org) using familiar GraphQL syntax.

## Features

- GraphQL schema for querying bugs and bug logs
- Type-safe data models powered by Pydantic
- Seamless integration between Pydantic models and GraphQL types via graphene-pydantic
- Command-line interface for quick access

## Requirements

- Python 3.15 (see `pyproject.toml` for the supported range)
- Poetry for dependency management

## Installation

```bash
git clone https://github.com/conao3/python-debbugs-graphene.git
cd python-debbugs-graphene
poetry install
```

## Usage

### Command Line

Without arguments, the command still prints the original smoke-test greeting.
Use `--query` to execute a GraphQL document and print its JSON response:

```bash
poetry run debbugs-graphene --query '{ bugLog { msgNum } }'
```

To look up bug numbers, supply a Debbugs SOAP endpoint. This example makes a
request to the configured tracker:

```bash
poetry run debbugs-graphene \
  --endpoint https://debbugs.gnu.org/cgi/soap.cgi \
  --query 'query ($id: Int!) { bug(bugNum: $id) { bugNum subject tags } }' \
  --variables '{"id": 952}'
```

The command exits with status 1 for GraphQL errors and 2 for invalid command
line arguments. The JSON response can contain both data and errors.

### As a Library

```python
from debbugs_graphene.client import DebbugsClient
from debbugs_graphene.graphene.schema import schema

client = DebbugsClient("https://debbugs.gnu.org/cgi/soap.cgi", timeout=10)
result = schema.execute(
    """
    query BugAndLog($id: Int!) {
        bug(bugNum: $id) {
            bugNum
            subject
            package
            severity
            tags
        }
        bugLogs(bugNum: $id) {
            msgNum
            header
            body
            attachments
        }
    }
    """,
    variable_values={"id": 952},
    context_value={"client": client},
)
print(result.formatted)
```

- `bug(bugNum: …)` returns the bug status or `null` if the tracker returns no
  matching record. Without a number, `bug` returns `null` without a request.
  Tracker-specific pending states outside the original enum are returned as
  `null` without dropping the rest of the bug record.
- `bugLogs(bugNum: …)` returns all log entries in server order, or an empty list
  when the tracker returns no entries.
- `bugLog(bugNum: …)` returns the first entry or `null` for an empty log.
  Without a number, it returns the original sample entry without a request.
- A lookup requires a configured client. Transport, SOAP, and decoding failures
  are reported as GraphQL errors instead of being treated as empty results.

To bypass GraphQL, call `client.get_status([952])` for a dictionary keyed by bug
number, or `client.get_bug_log(952)` for a list of log entries. These methods
raise `DebbugsError` on transport or protocol failures. Bug numbers must be
positive 32-bit integers. The client accepts an optional caller-owned
`requests.Session`, for example to pass in a fake transport in tests.

## Data Models

The library provides comprehensive data models for bug tracking:

**Bug** - Complete bug report information including:
- Bug number, subject, and summary
- Originator, owner, and maintainer details
- Severity, tags, and package information
- Version tracking (found/fixed versions)
- Status flags (archived, pending, forwarded)
- Timestamps for creation and modifications

**BugLog** - Bug log entries containing:
- Message number
- Header and body content
- Attachment names when supplied as text or string-array entries

## Project Structure

```
src/debbugs_graphene/
├── cli.py                  # Command-line interface
├── types.py                # Pydantic data models
├── client/                 # SOAP client implementation
│   └── method/             # API method handlers
│       ├── get_bugs.py
│       ├── get_bug_log.py
│       ├── get_newest_bugs.py
│       └── get_status.py
└── graphene/               # GraphQL layer
    ├── model.py            # GraphQL object types
    └── schema.py           # GraphQL schema definition
```

## License

See LICENSE file for details.

## Contributing

Run the tests after installing the dependencies:

```bash
poetry run python -W error -m unittest discover -s tests -v
```

The suite uses synthetic SOAP responses and does not contact a live tracker.
Contributions are welcome. Please open an issue or submit a pull request on GitHub.
