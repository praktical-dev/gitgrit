"""Whether someone has signed the ``gitgrit`` command line in to this
instance: what their coding agent uses GitGrit through."""
from oauth2_provider.models import get_refresh_token_model

CLI_CLIENT_ID = "gitgrit-cli"


def has_signed_in_cli(user) -> bool:
    return get_refresh_token_model().objects.filter(
        user=user, application__client_id=CLI_CLIENT_ID, revoked__isnull=True
    ).exists()
