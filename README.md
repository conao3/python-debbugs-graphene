<p align="center"><img src="docs/assets/banner.png" alt="debbugs-graphene: An early GraphQL API prototype for Debbugs bug reports, built with Graphene" width="880"></p>
<p align="center"><strong>An early GraphQL API prototype for Debbugs bug reports, built with Graphene</strong></p>
<p align="center"><a href="https://github.com/conao3/python-debbugs-graphene/actions/workflows/ci.yml"><img src="https://github.com/conao3/python-debbugs-graphene/actions/workflows/ci.yml/badge.svg?branch=master" alt="CI"></a> <a href="LICENSE"><img src="https://img.shields.io/github/license/conao3/python-debbugs-graphene" alt="License"></a> <a href="https://github.com/conao3/python-debbugs-graphene/stargazers"><img src="https://img.shields.io/github/stars/conao3/python-debbugs-graphene?style=flat" alt="GitHub stars"></a></p>
<p align="center"><a href="#installation">Installation</a> | <a href="#usage">Usage</a> | <a href="#license">License</a></p>

Querying Debbugs instances directly through their SOAP interface requires handling verbose XML envelopes and untyped responses. `debbugs-graphene` is an early GraphQL prototype built with Graphene and `graphene-pydantic` that wraps the Debbugs SOAP API behind typed GraphQL queries executable from the command line.

## Installation

This package is installed from source with Poetry:

```bash
git clone https://github.com/conao3/python-debbugs-graphene.git
cd python-debbugs-graphene
poetry install
```

## Usage

Run a GraphQL query against a Debbugs SOAP endpoint:

```bash
poetry run debbugs-graphene \
  --query '{ status(bugnumber: 100000) { bugNum subject package severity } }'
```

Pass a custom SOAP endpoint or JSON variables when needed:

```bash
poetry run debbugs-graphene \
  --endpoint https://debbugs.gnu.org/cgi/soap.cgi \
  --query 'query($id: Int!) { status(bugnumber: $id) { bugNum subject } }' \
  --variables '{"id": 100000}'
```

Sample JSON output:

```json
{
  "data": {
    "status": {
      "bugNum": 100000,
      "subject": "Example bug report",
      "package": "emacs",
      "severity": "normal"
    }
  }
}
```

## CLI Options

- `--query`: GraphQL query string to execute
- `--endpoint URL`: target Debbugs SOAP endpoint URL
- `--variables JSON`: optional JSON object of GraphQL query variables

## License

Apache-2.0. See [LICENSE](LICENSE) for details.
