from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('officer/', views.officer_complaints, name='officer_complaints'),
    path('officer/complaint/<int:pk>/', views.officer_complaint_detail, name='officer_complaint_detail'),
    path('admin/', views.admin_dashboard, name='admin_dashboard'),
    path('admin/unclassified/', views.unclassified_queue, name='unclassified_queue'),
    path('admin/assign/<int:pk>/', views.assign_complaint, name='assign_complaint'),
    path('admin/complaints/', views.all_complaints, name='all_complaints'),
    path('admin/export-csv/', views.export_complaints_csv, name='export_complaints_csv'),
    path('admin/manage/', views.manage_departments, name='manage_departments'),
]
