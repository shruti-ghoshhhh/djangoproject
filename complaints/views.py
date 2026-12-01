import re
from datetime import timedelta
from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from accounts.decorators import role_required
from ml.predictor import predict_grievance
from .forms import ComplaintSubmitForm, FeedbackForm
from .models import Category, Complaint, ComplaintUpdate, Department
from .services import (
    detect_duplicate_complaint,
    get_least_loaded_officer,
    send_complaint_notification,
)


def landing_view(request):
    resolved_qs = Complaint.objects.filter(status=Complaint.Status.RESOLVED, resolved_at__isnull=False)
    avg_hours = None
    if resolved_qs.exists():
        total_hours = sum(
            max((c.resolved_at - c.created_at).total_seconds() / 3600.0, 0.5)
            for c in resolved_qs
        )
        avg_hours = round(total_hours / resolved_qs.count(), 1)

    stats = {
        'total': Complaint.objects.count(),
        'resolved': Complaint.objects.filter(status=Complaint.Status.RESOLVED).count(),
        'in_progress': Complaint.objects.filter(
            status__in=[Complaint.Status.SUBMITTED, Complaint.Status.ASSIGNED, Complaint.Status.IN_PROGRESS]
        ).count(),
        'departments': Department.objects.count(),
        'avg_resolution_hours': avg_hours or 24.0,
    }
    return render(request, 'landing.html', {'stats': stats})


@role_required('citizen')
def citizen_dashboard(request):
    qs = Complaint.objects.filter(user=request.user)
    stats = {
        'total': qs.count(),
        'pending': qs.exclude(status=Complaint.Status.RESOLVED).count(),
        'resolved': qs.filter(status=Complaint.Status.RESOLVED).count(),
        'high_priority': qs.filter(priority__in=[Complaint.Priority.HIGH, Complaint.Priority.URGENT]).exclude(status=Complaint.Status.RESOLVED).count(),
    }
    recent_complaints = qs.select_related('category', 'department')[:6]
    return render(request, 'complaints/citizen_dashboard.html', {
        'stats': stats,
        'recent_complaints': recent_complaints,
    })


@role_required('citizen')
def submit_complaint(request):
    if request.method == 'POST':
        form = ComplaintSubmitForm(request.POST, request.FILES)
        if form.is_valid():
            complaint = form.save(commit=False)
            complaint.user = request.user

            prediction = predict_grievance(complaint.title, complaint.description)
            complaint.confidence = prediction['confidence']
            complaint.priority = prediction['priority']

            assigned_officer = None
            if not prediction['is_unclassified'] and prediction['category']:
                cat = Category.objects.filter(name__iexact=prediction['category']).select_related('department').first()
                if cat:
                    complaint.category = cat
                    complaint.department = cat.department
                    complaint.due_at = timezone.now() + timedelta(hours=cat.sla_hours)
                    assigned_officer = get_least_loaded_officer(cat.department)
                    if assigned_officer:
                        complaint.assigned_officer = assigned_officer
                        complaint.status = Complaint.Status.ASSIGNED
            else:
                complaint.due_at = timezone.now() + timedelta(hours=48)

            dup, sim_score = detect_duplicate_complaint(
                complaint.title,
                complaint.description,
                department=complaint.department,
            )
            if dup:
                complaint.possible_duplicate = dup

            complaint.save()

            if complaint.is_unclassified:
                remark = (
                    f"Complaint submitted (ML confidence {complaint.confidence_percent}% < 50%). "
                    "Routed to Admin Unclassified Queue for manual review."
                )
            elif assigned_officer:
                remark = (
                    f"Auto-classified as {complaint.category.name} ({complaint.confidence_percent}% confidence). "
                    f"Routed to {complaint.department.name} and auto-assigned to {assigned_officer.get_full_name() or assigned_officer.username}."
                )
            else:
                remark = (
                    f"Auto-classified as {complaint.category.name} ({complaint.confidence_percent}% confidence). "
                    f"Routed to {complaint.department.name}."
                )

            if dup:
                remark += f" [Flagged as possible duplicate of {dup.tracking_id} ({int(sim_score * 100)}% match)]"

            ComplaintUpdate.objects.create(
                complaint=complaint,
                officer=assigned_officer,
                status=complaint.status,
                remark=remark,
            )

            send_complaint_notification(
                complaint,
                subject=f"[{complaint.tracking_id}] Grievance Received — CivicPulse",
                message=(
                    f"Hello {request.user.first_name or request.user.username},\n\n"
                    f"Your grievance {complaint.tracking_id} ('{complaint.title}') has been logged.\n"
                    f"Category: {complaint.category.name if complaint.category else 'Unclassified'}\n"
                    f"Priority: {complaint.priority}\n"
                    f"Status: {complaint.status}\n\n"
                    f"Track anytime using ID: {complaint.tracking_id}"
                ),
            )

            messages.success(
                request,
                f'Complaint {complaint.tracking_id} submitted! Priority: {complaint.priority}.',
            )
            return redirect('complaints:complaint_detail', pk=complaint.pk)
    else:
        form = ComplaintSubmitForm()

    return render(request, 'complaints/submit_complaint.html', {'form': form})


@role_required('citizen')
def my_complaints(request):
    qs = Complaint.objects.filter(user=request.user).select_related('category', 'department')
    status_filter = request.GET.get('status', '').strip()
    search = request.GET.get('q', '').strip()

    if status_filter:
        qs = qs.filter(status=status_filter)
    if search:
        qs = qs.filter(Q(title__icontains=search) | Q(location__icontains=search) | Q(description__icontains=search))

    return render(request, 'complaints/my_complaints.html', {
        'complaints': qs,
        'status_filter': status_filter,
        'search': search,
        'statuses': Complaint.Status.choices,
    })


@role_required('citizen', 'officer', 'admin')
def complaint_detail(request, pk):
    complaint = get_object_or_404(
        Complaint.objects.select_related('user', 'category', 'department', 'assigned_officer', 'possible_duplicate'),
        pk=pk,
    )
    user = request.user

    if user.is_citizen and complaint.user != user:
        messages.error(request, 'You can only view your own complaints.')
        return redirect('complaints:my_complaints')
    if user.is_officer and complaint.department != user.department:
        messages.error(request, 'This complaint belongs to another department.')
        return redirect('dashboard:officer_complaints')

    feedback_form = None
    existing_feedback = getattr(complaint, 'feedback', None)
    if user.is_citizen and complaint.user == user and complaint.status == Complaint.Status.RESOLVED and not existing_feedback:
        if request.method == 'POST':
            feedback_form = FeedbackForm(request.POST)
            if feedback_form.is_valid():
                fb = feedback_form.save(commit=False)
                fb.complaint = complaint
                fb.save()
                messages.success(request, 'Thank you for your feedback!')
                return redirect('complaints:complaint_detail', pk=complaint.pk)
        else:
            feedback_form = FeedbackForm()

    # Allow Admin to directly resolve, update status, or reassign any complaint
    from django.contrib.auth import get_user_model
    UserModel = get_user_model()
    if user.is_admin_role and request.method == 'POST' and request.POST.get('admin_action') == 'update':
        new_status = request.POST.get('status', complaint.status)
        remark = request.POST.get('remark', '').strip() or f'Status updated to {new_status} by Admin.'
        cat_id = request.POST.get('category')
        officer_id = request.POST.get('officer')

        if cat_id:
            cat = Category.objects.filter(pk=cat_id).select_related('department').first()
            if cat:
                complaint.category = cat
                complaint.department = cat.department
                if not complaint.due_at:
                    complaint.due_at = complaint.created_at + timedelta(hours=cat.sla_hours)

        if officer_id:
            off = UserModel.objects.filter(pk=officer_id, role=UserModel.Role.OFFICER).first()
            if off:
                complaint.assigned_officer = off

        complaint.status = new_status
        if new_status == Complaint.Status.RESOLVED and not complaint.resolved_at:
            complaint.resolved_at = timezone.now()
        complaint.save()

        ComplaintUpdate.objects.create(
            complaint=complaint,
            officer=user,
            status=new_status,
            remark=remark,
        )
        send_complaint_notification(
            complaint,
            subject=f"[{complaint.tracking_id}] Status Updated to {new_status}",
            message=f"Your grievance {complaint.tracking_id} is now {new_status}.\nRemark: {remark}",
        )
        messages.success(request, f'{complaint.tracking_id} updated to {new_status}.')
        return redirect('complaints:complaint_detail', pk=complaint.pk)

    updates = complaint.updates.select_related('officer').all()
    admin_categories = Category.objects.select_related('department').all() if user.is_admin_role else []
    admin_officers = UserModel.objects.filter(role=UserModel.Role.OFFICER).select_related('department') if user.is_admin_role else []
    return render(request, 'complaints/complaint_detail.html', {
        'complaint': complaint,
        'updates': updates,
        'feedback_form': feedback_form,
        'existing_feedback': existing_feedback,
        'admin_categories': admin_categories,
        'admin_officers': admin_officers,
        'statuses': Complaint.Status.choices,
    })


def track_lookup(request):
    query = request.GET.get('q', '').strip()
    complaint = None
    not_found = False

    if query:
        digits = re.sub(r'\D', '', query)
        if digits:
            complaint = Complaint.objects.select_related('category', 'department').filter(pk=int(digits)).first()
        if not complaint:
            not_found = True

    updates = complaint.updates.select_related('officer').all() if complaint else []
    return render(request, 'complaints/track_lookup.html', {
        'query': query,
        'complaint': complaint,
        'updates': updates,
        'not_found': not_found,
    })
