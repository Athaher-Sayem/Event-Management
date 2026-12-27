from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("events", "0005_copy_rsvps_to_tickets")]
    operations = [
        migrations.RemoveField("event", "participants"),
        migrations.DeleteModel("RSPV"),
    ]
