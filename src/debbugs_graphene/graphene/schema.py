"""GraphQL fields for querying Debbugs bug status and logs."""

from collections.abc import Mapping

import graphene
from graphql import GraphQLError

from .. import types
from ..client import DebbugsClient
from . import model


def _client(info: graphene.ResolveInfo) -> DebbugsClient:
    context = info.context
    if not isinstance(context, Mapping) or context.get("client") is None:
        raise GraphQLError("Configure a Debbugs client to look up a bug number.")
    return context["client"]


class Query(graphene.ObjectType):
    bug = graphene.Field(model.Bug, bug_num=graphene.Int())
    bug_log = graphene.Field(model.BugLog, bug_num=graphene.Int())
    bug_logs = graphene.List(
        graphene.NonNull(model.BugLog), bug_num=graphene.Int(required=True)
    )

    @staticmethod
    def resolve_bug(parent, info, bug_num=None):
        if bug_num is None:
            return None
        return _client(info).get_status([bug_num]).get(bug_num)

    @staticmethod
    def resolve_bug_log(parent, info, bug_num=None):
        if bug_num is None:
            return types.BugLog(msg_num=1, header="header", body="body", attachments=[])
        logs = _client(info).get_bug_log(bug_num)
        return logs[0] if logs else None

    @staticmethod
    def resolve_bug_logs(parent, info, bug_num):
        return _client(info).get_bug_log(bug_num)


schema = graphene.Schema(query=Query)
