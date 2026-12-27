from django.urls import path

from events import views

urlpatterns = [
    path("", views.event_list, name="home"),
    path("about/", views.about, name="about_us"),
    path("events/<int:event_id>/", views.event_detail, name="event_detail"),
    path("events/<int:event_id>/join/", views.join_event, name="join_event"),
    path("tickets/", views.my_tickets, name="my_tickets"),
    path("tickets/<uuid:code>/", views.ticket_detail, name="ticket"),
    path("tickets/<uuid:code>/leave/", views.leave_event, name="leave_event"),
    path("check-in/<uuid:code>/", views.check_in, name="check_in"),
    path("manage/", views.manage_events, name="manage_events"),
    path("manage/events/new/", views.create_event, name="create_event"),
    path("manage/events/<int:event_id>/edit/", views.edit_event, name="edit_event"),
    path("manage/events/<int:event_id>/delete/", views.delete_event, name="delete_event"),
    path("manage/events/<int:event_id>/attendees/", views.attendees, name="attendees"),
    path("manage/people/", views.people, name="people"),
    path("manage/people/<int:user_id>/role/", views.change_role, name="change_role"),
    path("manage/people/<int:user_id>/delete/", views.delete_person, name="delete_person"),
]
