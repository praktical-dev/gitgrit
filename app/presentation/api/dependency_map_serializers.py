from rest_framework import serializers


class ProjectGuessSerializer(serializers.Serializer):
    project_id = serializers.CharField()
    project = serializers.CharField()
    status = serializers.ChoiceField(choices=["none", "pending", "running", "ok", "failed"])
    guessed_at = serializers.DateTimeField(allow_null=True, help_text="When the last successful guess finished.")
    commit = serializers.CharField(help_text="The commit that guess read; empty when not recorded.")
    model = serializers.CharField(help_text="The model that guessed; empty when not recorded.")
    error = serializers.CharField(help_text="Why the last guess failed, when it did.")


class DependencyMapSerializer(serializers.Serializer):
    enabled = serializers.BooleanField()
    schedule = serializers.CharField(help_text="Five-field cron, read in `time_zone`.")
    time_zone = serializers.CharField()
    model = serializers.CharField(help_text="`role:<name>` or `model:<provider id>:<model>`.")
    model_label = serializers.CharField()
    next_run_at = serializers.DateTimeField(allow_null=True)
    last_run_at = serializers.DateTimeField(allow_null=True)
    projects = ProjectGuessSerializer(many=True, help_text="Each project's last guess, newest first.")


class DependencyMapUpdateSerializer(serializers.Serializer):
    enabled = serializers.BooleanField(required=False)
    schedule = serializers.CharField(
        required=False, help_text="A cron, a macro such as `@daily`, or a preset: `daily`, `weekly`, `hourly`."
    )
    time_zone = serializers.CharField(required=False, help_text="An IANA name, e.g. `Europe/Madrid`.")
    model = serializers.CharField(required=False, help_text="`role:<name>` or `model:<provider id>:<model>`.")


class GuessNowSerializer(serializers.Serializer):
    queued = serializers.IntegerField(help_text="Projects asked to guess again.")
