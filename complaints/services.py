from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.db.models import Count, Q
from ml.predictor import find_similar_complaint

User = get_user_model()


def get_least_loaded_officer(department):
    """Return the officer in `department` with the fewest non-resolved complaints."""
    if not department:
        return None
    return (
        User.objects.filter(role=User.Role.OFFICER, department=department, is_active=True)
        .annotate(
            open_count=Count(
                'assigned_complaints',
                filter=~Q(assigned_complaints__status='Resolved'),
            )
        )
        .order_by('open_count', 'id')
        .first()
    )


def detect_duplicate_complaint(title: str, description: str, department=None, exclude_pk=None):
    """Return (matched_complaint, similarity_score) or (None, 0.0)."""
    from complaints.models import Complaint

    qs = Complaint.objects.exclude(status=Complaint.Status.RESOLVED)
    if department:
        qs = qs.filter(department=department)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)

    candidates = [(c.pk, f"{c.title} {c.description}") for c in qs[:100]]
    result = find_similar_complaint(f"{title} {description}", candidates, threshold=0.68)
    if not result:
        return None, 0.0
    matched_id, score = result
    return Complaint.objects.filter(pk=matched_id).first(), score


def send_complaint_notification(complaint, subject: str, message: str):
    """Send an email notification to the complaint's citizen (console backend in dev)."""
    recipient = getattr(complaint.user, 'email', '')
    if not recipient:
        return
    send_mail(
        subject=subject,
        message=message,
        from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@civicpulse.local'),
        recipient_list=[recipient],
        fail_silently=True,
    )
