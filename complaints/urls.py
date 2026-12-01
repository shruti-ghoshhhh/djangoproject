from django.urls import path
from . import views

app_name = 'complaints'

urlpatterns = [
    path('dashboard/', views.citizen_dashboard, name='citizen_dashboard'),
    path('submit/', views.submit_complaint, name='submit_complaint'),
    path('my/', views.my_complaints, name='my_complaints'),
    path('track/', views.track_lookup, name='track_lookup'),
    path('<int:pk>/', views.complaint_detail, name='complaint_detail'),
]
