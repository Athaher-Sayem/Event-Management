from django.contrib import admin

from events.models import Category, Event, Ticket


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ["event_name", "date_time", "category", "capacity", "organizer"]
    list_filter = ["category"]
    search_fields = ["event_name", "location"]


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    """Read only: places are given out by events.tickets."""

    list_display = ["event", "user", "status", "checked_in_at"]
    list_filter = ["status"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


admin.site.register(Category)
