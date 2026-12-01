from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from complaints.models import Category, Complaint, ComplaintUpdate, Department, Feedback

User = get_user_model()

INITIAL_CATEGORIES = [
    ('Water', 'Water Supply & Pipeline Department', 'Handles water supply, leaks, contamination, and drainage.', 24),
    ('Electricity', 'Electricity & Power Department', 'Handles power outages, transformers, streetlights, and billing.', 12),
    ('Roads', 'Roads & Public Works Department', 'Handles potholes, road repairs, bridges, and traffic signals.', 48),
    ('Sanitation', 'Sanitation & Waste Management', 'Handles garbage collection, sewage, and public cleanliness.', 24),
    ('Health', 'Public Health Department', 'Handles hospitals, clinics, sanitation hazards, and disease control.', 12),
    ('Police', 'Police & Public Safety', 'Handles law and order, theft, noise, and neighborhood safety.', 6),
    ('Education', 'Education Department', 'Handles public schools, teachers, infrastructure, and scholarships.', 72),
    ('Other', 'General Administration', 'Handles miscellaneous civic grievances and general inquiries.', 72),
]


class Command(BaseCommand):
    help = 'Seeds initial departments, categories, demo users, and sample complaints.'

    def handle(self, *args, **options):
        dept_map = {}
        cat_map = {}

        for cat_name, dept_name, dept_desc, sla_hrs in INITIAL_CATEGORIES:
            dept, _ = Department.objects.get_or_create(
                name=dept_name,
                defaults={'description': dept_desc},
            )
            cat, _ = Category.objects.get_or_create(
                name=cat_name,
                defaults={'department': dept, 'sla_hours': sla_hrs},
            )
            if cat.sla_hours != sla_hrs:
                cat.sla_hours = sla_hrs
                cat.save(update_fields=['sla_hours'])
            dept_map[cat_name] = dept
            cat_map[cat_name] = cat

        self.stdout.write(self.style.SUCCESS(f'Seeded {len(dept_map)} departments and categories.'))

        # Admin user
        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@civicgrievance.local',
                'role': User.Role.ADMIN,
                'is_staff': True,
                'is_superuser': True,
                'first_name': 'System',
                'last_name': 'Admin',
            },
        )
        if created:
            admin_user.set_password('admin123')
            admin_user.save()

        # Demo citizen
        citizen_user, created = User.objects.get_or_create(
            username='citizen1',
            defaults={
                'email': 'citizen1@example.com',
                'phone': '9876543210',
                'role': User.Role.CITIZEN,
                'first_name': 'Aarav',
                'last_name': 'Sharma',
            },
        )
        if created:
            citizen_user.set_password('citizen123')
            citizen_user.save()

        # Demo officers (one per key department)
        officer_specs = [
            ('officer_water', 'Water', 'Riya', 'Verma'),
            ('officer_elec', 'Electricity', 'Vikram', 'Patel'),
            ('officer_roads', 'Roads', 'Neha', 'Gupta'),
            ('officer_sanitation', 'Sanitation', 'Arjun', 'Nair'),
            ('officer_health', 'Health', 'Priya', 'Menon'),
            ('officer_police', 'Police', 'Karan', 'Singh'),
            ('officer_edu', 'Education', 'Meera', 'Joshi'),
            ('officer_other', 'Other', 'Suresh', 'Rao'),
        ]
        officers = {}
        for uname, cat_key, fname, lname in officer_specs:
            off, created = User.objects.get_or_create(
                username=uname,
                defaults={
                    'email': f'{uname}@civicgrievance.local',
                    'phone': '9000000000',
                    'role': User.Role.OFFICER,
                    'department': dept_map[cat_key],
                    'first_name': fname,
                    'last_name': lname,
                },
            )
            if created:
                off.set_password('officer123')
                off.save()
            officers[cat_key] = off

        self.stdout.write(self.style.SUCCESS('Seeded demo admin, citizen, and department officers.'))

        # Sample complaints if none exist
        if Complaint.objects.count() == 0:
            now = timezone.now()
            samples = [
                {
                    'title': 'Burst water main flooding Main Street',
                    'description': 'A major water pipeline burst near Sector 4 market, wasting thousands of liters and flooding the road since morning. Urgent repair needed.',
                    'location': 'Sector 4 Market, Main Street',
                    'cat': 'Water',
                    'priority': Complaint.Priority.HIGH,
                    'status': Complaint.Status.IN_PROGRESS,
                    'confidence': 0.92,
                    'days_ago': 3,
                },
                {
                    'title': 'Frequent power cuts in Green Park',
                    'description': 'Our neighborhood has been facing 6-hour power outages every night for the past 4 days. Voltage fluctuations are damaging appliances.',
                    'location': 'Green Park Block B',
                    'cat': 'Electricity',
                    'priority': Complaint.Priority.HIGH,
                    'status': Complaint.Status.ASSIGNED,
                    'confidence': 0.89,
                    'days_ago': 5,
                },
                {
                    'title': 'Deep potholes on Station Road',
                    'description': 'Multiple large potholes near the railway overbridge are causing traffic jams and two-wheeler accidents.',
                    'location': 'Station Road, Near Overbridge',
                    'cat': 'Roads',
                    'priority': Complaint.Priority.HIGH,
                    'status': Complaint.Status.RESOLVED,
                    'confidence': 0.94,
                    'days_ago': 12,
                },
                {
                    'title': 'Garbage not collected for a week',
                    'description': 'Overflowing dustbins near Lane 7 have not been cleared for 7 days, causing foul smell and stray dogs.',
                    'location': 'Lane 7, Gandhi Nagar',
                    'cat': 'Sanitation',
                    'priority': Complaint.Priority.HIGH,
                    'status': Complaint.Status.SUBMITTED,
                    'confidence': 0.88,
                    'days_ago': 1,
                },
                {
                    'title': 'Broken desks in Government Primary School',
                    'description': 'Classrooms 3 and 4 have broken benches and leaking roof during rain affecting children.',
                    'location': 'Govt Primary School, Ward 11',
                    'cat': 'Education',
                    'priority': Complaint.Priority.HIGH,
                    'status': Complaint.Status.RESOLVED,
                    'confidence': 0.85,
                    'days_ago': 18,
                },
                {
                    'title': 'Unclear miscellaneous civic request',
                    'description': 'Need clarification on local community hall booking rules and timings.',
                    'location': 'Community Center, Ward 2',
                    'cat': None,
                    'priority': Complaint.Priority.LOW,
                    'status': Complaint.Status.SUBMITTED,
                    'confidence': 0.31,
                    'days_ago': 2,
                },
            ]

            for s in samples:
                cat_obj = cat_map[s['cat']] if s['cat'] else None
                dept_obj = dept_map[s['cat']] if s['cat'] else None
                officer_obj = officers[s['cat']] if s['cat'] and s['status'] != Complaint.Status.SUBMITTED else None

                c = Complaint.objects.create(
                    user=citizen_user,
                    title=s['title'],
                    description=s['description'],
                    location=s['location'],
                    category=cat_obj,
                    department=dept_obj,
                    priority=s['priority'],
                    status=s['status'],
                    confidence=s['confidence'],
                    assigned_officer=officer_obj,
                )
                created_time = now - timedelta(days=s['days_ago'])
                sla_hrs = cat_obj.sla_hours if cat_obj else 48
                due_time = created_time + timedelta(hours=sla_hrs)
                resolved_time = (created_time + timedelta(hours=14)) if s['status'] == Complaint.Status.RESOLVED else None
                Complaint.objects.filter(pk=c.pk).update(
                    created_at=created_time,
                    due_at=due_time,
                    resolved_at=resolved_time,
                )

                ComplaintUpdate.objects.create(
                    complaint=c,
                    officer=None,
                    status=Complaint.Status.SUBMITTED,
                    remark='Complaint submitted by citizen.',
                )
                if s['status'] in (Complaint.Status.ASSIGNED, Complaint.Status.IN_PROGRESS, Complaint.Status.RESOLVED):
                    ComplaintUpdate.objects.create(
                        complaint=c,
                        officer=officer_obj,
                        status=Complaint.Status.ASSIGNED,
                        remark=f'Assigned to {dept_obj.name}.',
                    )
                if s['status'] in (Complaint.Status.IN_PROGRESS, Complaint.Status.RESOLVED):
                    ComplaintUpdate.objects.create(
                        complaint=c,
                        officer=officer_obj,
                        status=Complaint.Status.IN_PROGRESS,
                        remark='Field team dispatched for inspection and repair.',
                    )
                if s['status'] == Complaint.Status.RESOLVED:
                    ComplaintUpdate.objects.create(
                        complaint=c,
                        officer=officer_obj,
                        status=Complaint.Status.RESOLVED,
                        remark='Issue resolved and verified on site.',
                    )
                    Feedback.objects.create(
                        complaint=c,
                        rating=5,
                        comment='Quick response and clean resolution!',
                    )

            self.stdout.write(self.style.SUCCESS(f'Seeded {len(samples)} sample complaints.'))

        # Backfill due_at / resolved_at on any existing complaints missing them
        for c in Complaint.objects.filter(due_at__isnull=True).select_related('category'):
            sla_hrs = c.category.sla_hours if c.category else 48
            c.due_at = c.created_at + timedelta(hours=sla_hrs)
            if c.status == Complaint.Status.RESOLVED and not c.resolved_at:
                c.resolved_at = c.created_at + timedelta(hours=16)
            c.save(update_fields=['due_at', 'resolved_at'])
