from django.db import migrations

OLD_DEFAULT_IMAGE = "default_img.jpg"


def forwards(apps, schema_editor):
    Event = apps.get_model("events", "Event")
    Ticket = apps.get_model("events", "Ticket")
    RSPV = apps.get_model("events", "RSPV")
    pairs = set(Event.participants.through.objects.values_list("event_id", "user_id"))
    pairs |= set(RSPV.objects.values_list("event_id", "user_id"))
    Ticket.objects.bulk_create(
        [Ticket(event_id=event, user_id=user) for event, user in sorted(pairs)]
    )
    Event.objects.filter(image=OLD_DEFAULT_IMAGE).update(image="")
    for name in ("Admin", "Organizer", "Participant"):
        apps.get_model("auth", "Group").objects.get_or_create(name=name)


def backwards(apps, schema_editor):
    Event = apps.get_model("events", "Event")
    through = Event.participants.through
    for ticket in apps.get_model("events", "Ticket").objects.filter(status="going"):
        through.objects.get_or_create(event_id=ticket.event_id, user_id=ticket.user_id)
    Event.objects.filter(image="").update(image=OLD_DEFAULT_IMAGE)


class Migration(migrations.Migration):
    dependencies = [
        ("events", "0004_tickets"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]
    operations = [migrations.RunPython(forwards, backwards)]
