from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0004_agentrunstate_total_drafts_pending_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="knowledgedocument",
            name="doc_type",
            field=models.CharField(
                choices=[
                    ("internal", "Internal Knowledge (agent answers from these)"),
                    ("brochure", "Brochure / Attachment (sent with replies)"),
                ],
                default="internal",
                max_length=10,
            ),
        ),
    ]
