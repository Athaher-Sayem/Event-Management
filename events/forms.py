from django import forms

from events.models import Event, Ticket


class EventForm(forms.ModelForm):
    class Meta:
        model = Event
        fields = [
            "event_name",
            "event_description",
            "category",
            "location",
            "date_time",
            "capacity",
            "image",
        ]
        widgets = {
            "event_description": forms.Textarea(attrs={"rows": 5}),
            "date_time": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}
            ),
        }

    def clean_capacity(self):
        capacity = self.cleaned_data["capacity"]
        if capacity is not None and self.instance.pk:
            going = self.instance.tickets.filter(status=Ticket.GOING).count()
            if capacity < going:
                raise forms.ValidationError(f"{going} people already have a ticket")
        return capacity
