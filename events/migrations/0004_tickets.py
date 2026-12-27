from uuid import uuid4

import django.core.validators
import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("events", "0003_add_image_field_if_missing"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="category", options={"verbose_name_plural": "categories"}
        ),
        migrations.AlterField(
            "category", "cat_name", models.CharField(max_length=50, verbose_name="name")
        ),
        migrations.AlterField(
            "category", "cat_description", models.TextField(verbose_name="description")
        ),
        migrations.AlterField(
            "event", "event_name", models.CharField(max_length=200, verbose_name="name")
        ),
        migrations.AlterField(
            "event", "event_description", models.TextField(verbose_name="description")
        ),
        migrations.AlterField(
            "event",
            "date_time",
            models.DateTimeField(default=django.utils.timezone.now, verbose_name="date and time"),
        ),
        migrations.AlterField(
            "event",
            "category",
            models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="events",
                to="events.category",
            ),
        ),
        migrations.AlterField(
            "event", "image", models.ImageField(blank=True, upload_to="event_images/")
        ),
        migrations.AddField(
            "event",
            "capacity",
            models.PositiveIntegerField(
                blank=True,
                help_text="Leave empty for no limit. When full, people join a waiting list.",
                null=True,
                validators=[django.core.validators.MinValueValidator(1)],
                verbose_name="places",
            ),
        ),
        migrations.AddField(
            "event",
            "organizer",
            models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="organized_events",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.CreateModel(
            name="Ticket",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("code", models.UUIDField(default=uuid4, editable=False, unique=True)),
                (
                    "status",
                    models.CharField(
                        choices=[("going", "Going"), ("waiting", "Waiting list")],
                        default="going",
                        max_length=10,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("checked_in_at", models.DateTimeField(blank=True, null=True)),
                ("reminded_at", models.DateTimeField(blank=True, null=True)),
                (
                    "event",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="tickets",
                        to="events.event",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="tickets",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={"ordering": ["created_at", "pk"]},
        ),
        migrations.AddConstraint(
            "ticket",
            models.UniqueConstraint(fields=("event", "user"), name="one_ticket_per_person"),
        ),
    ]
