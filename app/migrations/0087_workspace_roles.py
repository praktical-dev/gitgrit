from django.db import migrations, models


def members_become_maintainers(apps, schema_editor):
    """A member could change standards, projects and stacks until now. That is
    a maintainer's role from here on, so everyone keeps what they can do."""
    apps.get_model("app", "Membership").objects.filter(role="member").update(role="maintainer")


def back_to_three_roles(apps, schema_editor):
    apps.get_model("app", "Membership").objects.filter(role__in=["maintainer", "viewer"]).update(role="member")
    apps.get_model("app", "WorkspaceInvitation").objects.filter(role__in=["maintainer", "viewer"]).update(role="member")


class Migration(migrations.Migration):

    dependencies = [
        ('app', '0086_tour_statistics'),
    ]

    operations = [
        migrations.AddField(
            model_name='apitoken',
            name='role',
            field=models.CharField(choices=[('maintainer', 'Maintainer'), ('member', 'Member'), ('viewer', 'Viewer')], db_default='maintainer', default='member', max_length=10),
        ),
        migrations.AlterField(
            model_name='membership',
            name='role',
            field=models.CharField(choices=[('owner', 'Owner'), ('admin', 'Admin'), ('maintainer', 'Maintainer'), ('member', 'Member'), ('viewer', 'Viewer')], default='member', max_length=10),
        ),
        migrations.AlterField(
            model_name='workspaceinvitation',
            name='role',
            field=models.CharField(choices=[('owner', 'Owner'), ('admin', 'Admin'), ('maintainer', 'Maintainer'), ('member', 'Member'), ('viewer', 'Viewer')], max_length=10),
        ),
        migrations.RunPython(members_become_maintainers, back_to_three_roles),
    ]
