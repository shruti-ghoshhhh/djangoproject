import csv
import json
from datetime import timedelta
from pathlib import Path
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db.models import Avg, Count, Q
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from accounts.decorators import role_required
from complaints.models import Category, Complaint, ComplaintUpdate, Department, Feedback
from complaints.services import send_complaint_notification
from .forms import (
    AdminAssignForm,
    CategoryForm,
    DepartmentForm,
    OfficerCreateForm,
    OfficerStatusUpdateForm,
)

User = get_user_model()


@role_required('officer')
def officer_complaints(request):
    if not request.user.department:
        messages.warning(request, 'Your officer account is not assigned to a department yet.')
        return render(request, 'dashboard/officer_complaints.html', {'complaints': []})

    base_qs = Complaint.objects.filter(department=request.user.department)
    qs = base_qs.select_related('user', 'category', 'assigned_officer')

    status_filter = request.GET.get('status', '').strip()
    priority_filter = request.GET.get('priority', '').strip()
    search = request.GET.get('q', '').strip()

    if status_filter:
        qs = qs.filter(status=status_filter)
    if priority_filter:
        qs = qs.filter(priority=priority_filter)
    if search:
        qs = qs.filter(Q(title__icontains=search) | Q(location__icontains=search))

    overdue_count = base_qs.exclude(status=Complaint.Status.RESOLVED).filter(due_at__lt=timezone.now()).count()
    avg_rating = Feedback.objects.filter(complaint__assigned_officer=request.user).aggregate(avg=Avg('rating'))['avg']

    stats = {
        'total': base_qs.count(),
        'pending': base_qs.exclude(status=Complaint.Status.RESOLVED).count(),
        'resolved': base_qs.filter(status=Complaint.Status.RESOLVED).count(),
        'overdue': overdue_count,
        'avg_rating': round(avg_rating, 1) if avg_rating else None,
    }

    return render(request, 'dashboard/officer_complaints.html', {
        'complaints': qs,
        'stats': stats,
        'status_filter': status_filter,
        'priority_filter': priority_filter,
        'search': search,
        'statuses': Complaint.Status.choices,
        'priorities': Complaint.Priority.choices,
    })


@role_required('officer')
def officer_complaint_detail(request, pk):
    complaint = get_object_or_404(
        Complaint.objects.select_related('user', 'category', 'department', 'assigned_officer', 'possible_duplicate'),
        pk=pk,
    )
    if complaint.department != request.user.department:
        messages.error(request, 'Access denied: this complaint is not in your department.')
        return redirect('dashboard:officer_complaints')

    if request.method == 'POST':
        form = OfficerStatusUpdateForm(request.POST)
        if form.is_valid():
            new_status = form.cleaned_data['status']
            remark = form.cleaned_data['remark']
            complaint.status = new_status
            if not complaint.assigned_officer:
                complaint.assigned_officer = request.user
            if new_status == Complaint.Status.RESOLVED and not complaint.resolved_at:
                complaint.resolved_at = timezone.now()
            complaint.save()

            ComplaintUpdate.objects.create(
                complaint=complaint,
                officer=request.user,
                status=new_status,
                remark=remark,
            )

            send_complaint_notification(
                complaint,
                subject=f"[{complaint.tracking_id}] Status Updated to {new_status}",
                message=(
                    f"Hello {complaint.user.first_name or complaint.user.username},\n\n"
                    f"Your grievance {complaint.tracking_id} ('{complaint.title}') is now: {new_status}.\n"
                    f"Officer Remark: {remark}\n"
                ),
            )

            messages.success(request, f'{complaint.tracking_id} updated to {new_status}.')
            return redirect('dashboard:officer_complaint_detail', pk=complaint.pk)
    else:
        initial_status = complaint.status if complaint.status != Complaint.Status.SUBMITTED else Complaint.Status.ASSIGNED
        form = OfficerStatusUpdateForm(initial={'status': initial_status})

    updates = complaint.updates.select_related('officer').all()
    return render(request, 'dashboard/officer_complaint_detail.html', {
        'complaint': complaint,
        'updates': updates,
        'form': form,
    })


@role_required('admin')
def admin_dashboard(request):
    total = Complaint.objects.count()
    resolved = Complaint.objects.filter(status=Complaint.Status.RESOLVED).count()
    unclassified = Complaint.objects.filter(category__isnull=True).count()
    overdue = Complaint.objects.exclude(status=Complaint.Status.RESOLVED).filter(due_at__lt=timezone.now()).count()
    pending = total - resolved

    # Doughnut: counts by category
    cat_counts = (
        Complaint.objects.values('category__name')
        .annotate(count=Count('id'))
        .order_by('-count')
    )
    cat_labels = [row['category__name'] or 'Unclassified' for row in cat_counts]
    cat_values = [row['count'] for row in cat_counts]

    # Line chart: complaints over time (daily)
    day_counts = (
        Complaint.objects.annotate(day=TruncDate('created_at'))
        .values('day')
        .annotate(count=Count('id'))
        .order_by('day')
    )
    time_labels = [row['day'].strftime('%b %d') if row['day'] else 'Unknown' for row in day_counts]
    time_values = [row['count'] for row in day_counts]

    # Bar chart: department workload (open vs resolved)
    depts = Department.objects.annotate(
        open_cnt=Count('complaints', filter=~Q(complaints__status=Complaint.Status.RESOLVED)),
        resolved_cnt=Count('complaints', filter=Q(complaints__status=Complaint.Status.RESOLVED)),
    ).order_by('name')
    dept_labels = [d.name.replace(' Department', '') for d in depts]
    dept_open = [d.open_cnt for d in depts]
    dept_resolved = [d.resolved_cnt for d in depts]

    ml_metrics = None
    metrics_path = Path(settings.BASE_DIR) / 'ml' / 'artifacts' / 'metrics.json'
    if metrics_path.exists():
        with metrics_path.open('r', encoding='utf-8') as f:
            ml_metrics = json.load(f)

    recent_complaints = Complaint.objects.select_related('user', 'category', 'department')[:6]

    return render(request, 'dashboard/admin_dashboard.html', {
        'stats': {
            'total': total,
            'pending': pending,
            'resolved': resolved,
            'unclassified': unclassified,
            'overdue': overdue,
        },
        'cat_labels_json': json.dumps(cat_labels),
        'cat_values_json': json.dumps(cat_values),
        'time_labels_json': json.dumps(time_labels),
        'time_values_json': json.dumps(time_values),
        'dept_labels_json': json.dumps(dept_labels),
        'dept_open_json': json.dumps(dept_open),
        'dept_resolved_json': json.dumps(dept_resolved),
        'ml_metrics': ml_metrics,
        'recent_complaints': recent_complaints,
    })


@role_required('admin')
def unclassified_queue(request):
    queue = Complaint.objects.filter(category__isnull=True).select_related('user')
    assign_form = AdminAssignForm()
    return render(request, 'dashboard/unclassified_queue.html', {
        'complaints': queue,
        'assign_form': assign_form,
    })


@role_required('admin')
def assign_complaint(request, pk):
    complaint = get_object_or_404(Complaint, pk=pk)
    if request.method == 'POST':
        form = AdminAssignForm(request.POST)
        if form.is_valid():
            cat = form.cleaned_data['category']
            officer = form.cleaned_data['officer']
            note = form.cleaned_data['remark'].strip()

            complaint.category = cat
            complaint.department = cat.department
            complaint.due_at = complaint.created_at + timedelta(hours=cat.sla_hours)
            if officer:
                complaint.assigned_officer = officer
            complaint.status = Complaint.Status.ASSIGNED
            complaint.save()

            remark = note or f'Manually classified as {cat.name} and routed to {cat.department.name} by Admin.'
            ComplaintUpdate.objects.create(
                complaint=complaint,
                officer=request.user,
                status=Complaint.Status.ASSIGNED,
                remark=remark,
            )
            messages.success(request, f'{complaint.tracking_id} routed to {cat.department.name}.')
        else:
            messages.error(request, 'Please select a valid category.')
    return redirect('dashboard:unclassified_queue')


@role_required('admin')
def all_complaints(request):
    qs = Complaint.objects.select_related('user', 'category', 'department', 'assigned_officer').all()
    status_filter = request.GET.get('status', '').strip()
    priority_filter = request.GET.get('priority', '').strip()
    dept_filter = request.GET.get('department', '').strip()
    date_from = request.GET.get('date_from', '').strip()
    date_to = request.GET.get('date_to', '').strip()
    sort = request.GET.get('sort', '-created_at').strip()
    search = request.GET.get('q', '').strip()

    if status_filter:
        qs = qs.filter(status=status_filter)
    if priority_filter:
        qs = qs.filter(priority=priority_filter)
    if dept_filter:
        qs = qs.filter(department_id=dept_filter)
    if date_from:
        qs = qs.filter(created_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(created_at__date__lte=date_to)
    if search:
        qs = qs.filter(Q(title__icontains=search) | Q(location__icontains=search) | Q(user__username__icontains=search))

    allowed_sorts = {'-created_at', 'created_at', 'priority', '-priority', 'status', 'due_at'}
    if sort in allowed_sorts:
        qs = qs.order_by(sort)

    return render(request, 'dashboard/all_complaints.html', {
        'complaints': qs,
        'departments': Department.objects.all(),
        'statuses': Complaint.Status.choices,
        'priorities': Complaint.Priority.choices,
        'status_filter': status_filter,
        'priority_filter': priority_filter,
        'dept_filter': dept_filter,
        'date_from': date_from,
        'date_to': date_to,
        'sort': sort,
        'search': search,
    })


@role_required('admin')
def export_complaints_csv(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="grievances_export.csv"'
    writer = csv.writer(response)
    writer.writerow(['Tracking ID', 'Title', 'Citizen', 'Category', 'Department', 'Priority', 'Status', 'Confidence', 'Overdue', 'Created At'])

    for c in Complaint.objects.select_related('user', 'category', 'department').all():
        writer.writerow([
            c.tracking_id,
            c.title,
            c.user.username,
            c.category.name if c.category else 'Unclassified',
            c.department.name if c.department else 'Unassigned',
            c.priority,
            c.status,
            f"{c.confidence_percent}%",
            'Yes' if c.is_overdue else 'No',
            c.created_at.strftime('%Y-%m-%d %H:%M'),
        ])
    return response


@role_required('admin')
def manage_departments(request):
    dept_form = DepartmentForm()
    cat_form = CategoryForm()
    officer_form = OfficerCreateForm()

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'add_department':
            dept_form = DepartmentForm(request.POST)
            if dept_form.is_valid():
                dept_form.save()
                messages.success(request, 'Department added.')
                return redirect('dashboard:manage_departments')
        elif action == 'add_category':
            cat_form = CategoryForm(request.POST)
            if cat_form.is_valid():
                cat_form.save()
                messages.success(request, 'Category added.')
                return redirect('dashboard:manage_departments')
        elif action == 'add_officer':
            officer_form = OfficerCreateForm(request.POST)
            if officer_form.is_valid():
                officer_form.save()
                messages.success(request, 'Officer account created.')
                return redirect('dashboard:manage_departments')

    departments = Department.objects.prefetch_related('categories', 'officers').all()
    officers = User.objects.filter(role=User.Role.OFFICER).select_related('department')
    return render(request, 'dashboard/manage_departments.html', {
        'departments': departments,
        'officers': officers,
        'dept_form': dept_form,
        'cat_form': cat_form,
        'officer_form': officer_form,
    })
