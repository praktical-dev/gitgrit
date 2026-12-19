"""Shapes of the workspace run-times endpoint, for the OpenAPI document."""
from rest_framework import serializers

RUNTIME_PERIODS = ("24h", "7d", "30d")
AI_FILTERS = ("yes", "no", "unknown")


class SpreadSerializer(serializers.Serializer):
    count = serializers.IntegerField(help_text="Runs that recorded this number.")
    median = serializers.FloatField(allow_null=True, help_text="Seconds; null when no run recorded it.")
    p90 = serializers.FloatField(allow_null=True, help_text="90th percentile, nearest rank: a value that occurred.")
    max = serializers.FloatField(allow_null=True)
    total = serializers.FloatField()


class WaitSharesSerializer(serializers.Serializer):
    target_seconds = serializers.FloatField(help_text="The wait nine runs in ten should start within.")
    within_target = serializers.FloatField(allow_null=True, help_text="Share of runs (0-1) that started within it.")
    quick_seconds = serializers.FloatField()
    within_quick = serializers.FloatField(allow_null=True, help_text="Share of runs that started within quick_seconds.")


class RuntimeGroupSerializer(serializers.Serializer):
    label = serializers.CharField()
    runs = serializers.IntegerField()
    runtime = SpreadSerializer(help_text="Run time in seconds.")
    wait = SpreadSerializer(help_text="Time in line in seconds: from queued to its sandbox starting.")
    not_recorded = serializers.IntegerField(help_text="Runs from before run times were recorded.")


class RuntimeRunSerializer(serializers.Serializer):
    id = serializers.CharField()
    queued_at = serializers.DateTimeField()
    started_at = serializers.DateTimeField(allow_null=True)
    standard = serializers.CharField()
    project = serializers.CharField()
    project_id = serializers.CharField()
    commit = serializers.CharField(help_text="Empty when the run had no commit check.")
    status = serializers.CharField()
    uses_llm = serializers.BooleanField(allow_null=True, help_text="Whether the standard asks for an LLM; null: not recorded.")
    wait_seconds = serializers.FloatField(allow_null=True)
    runtime_seconds = serializers.FloatField(allow_null=True)
    memory_limit_mb = serializers.IntegerField(allow_null=True)
    peak_memory_mb = serializers.FloatField(allow_null=True, help_text="Measured inside the sandbox.")
    cpu_seconds = serializers.FloatField(allow_null=True)


class WorkspaceRuntimesSerializer(serializers.Serializer):
    period = serializers.ChoiceField(choices=RUNTIME_PERIODS)
    starts = serializers.DateTimeField()
    filters = serializers.DictField(child=serializers.CharField(), help_text="The filters applied; empty means all.")
    runs = RuntimeRunSerializer(many=True, help_text="Newest first, at most `limit`.")
    run_count = serializers.IntegerField(help_text="All runs that match, beyond `limit` too.")
    runtime = SpreadSerializer()
    wait = SpreadSerializer()
    wait_shares = WaitSharesSerializer()
    by_standard = RuntimeGroupSerializer(many=True, help_text="Most total run time first.")
    by_project = RuntimeGroupSerializer(many=True)
    by_ai = RuntimeGroupSerializer(many=True, help_text="AI, Not AI and Not recorded.")
