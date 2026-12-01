from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from complaints.models import Category, Complaint, Department

User = get_user_model()


class GrievanceSystemTests(TestCase):
    def setUp(self):
        self.water_dept = Department.objects.create(name='Water Supply & Pipeline Department')
        self.elec_dept = Department.objects.create(name='Electricity & Power Department')
        self.roads_dept = Department.objects.create(name='Roads & Public Works Department')

        self.water_cat = Category.objects.create(name='Water', department=self.water_dept, sla_hours=24)
        self.elec_cat = Category.objects.create(name='Electricity', department=self.elec_dept, sla_hours=12)
        self.roads_cat = Category.objects.create(name='Roads', department=self.roads_dept, sla_hours=48)

        self.citizen = User.objects.create_user(
            username='test_citizen', email='cit@example.com', password='pw123456', role=User.Role.CITIZEN
        )
        self.officer_water_1 = User.objects.create_user(
            username='test_officer_1', password='pw123456', role=User.Role.OFFICER, department=self.water_dept
        )
        self.officer_water_2 = User.objects.create_user(
            username='test_officer_2', password='pw123456', role=User.Role.OFFICER, department=self.water_dept
        )
        self.admin = User.objects.create_user(
            username='test_admin', password='pw123456', role=User.Role.ADMIN
        )

    def test_role_access_protection(self):
        self.client.login(username='test_citizen', password='pw123456')
        self.assertEqual(self.client.get(reverse('dashboard:admin_dashboard')).status_code, 302)
        self.assertEqual(self.client.get(reverse('dashboard:officer_complaints')).status_code, 302)

    def test_ml_classification_urgent_sla_and_least_loaded_auto_assign(self):
        # Give officer_1 an existing open complaint so officer_2 is least-loaded
        Complaint.objects.create(
            user=self.citizen,
            title='Existing water leak',
            description='Tap leak',
            location='Ward 1',
            category=self.water_cat,
            department=self.water_dept,
            assigned_officer=self.officer_water_1,
            status=Complaint.Status.ASSIGNED,
        )

        self.client.login(username='test_citizen', password='pw123456')
        resp = self.client.post(reverse('complaints:submit_complaint'), {
            'title': 'Burst water pipeline flooding street',
            'description': 'No water for days and main pipe burst near Sector 4.',
            'location': 'Sector 4',
        })
        self.assertEqual(resp.status_code, 302)
        complaint = Complaint.objects.latest('id')
        self.assertEqual(complaint.category, self.water_cat)
        self.assertEqual(complaint.department, self.water_dept)
        self.assertEqual(complaint.priority, Complaint.Priority.URGENT)
        self.assertEqual(complaint.assigned_officer, self.officer_water_2)
        self.assertEqual(complaint.status, Complaint.Status.ASSIGNED)
        self.assertIsNotNone(complaint.due_at)

    def test_duplicate_detection_flags_similar_complaint(self):
        first = Complaint.objects.create(
            user=self.citizen,
            title='Deep potholes on MG Road near bus stand',
            description='Deep potholes on MG Road causing traffic accidents every morning.',
            location='MG Road',
            category=self.roads_cat,
            department=self.roads_dept,
            status=Complaint.Status.SUBMITTED,
        )
        self.client.login(username='test_citizen', password='pw123456')
        self.client.post(reverse('complaints:submit_complaint'), {
            'title': 'Deep potholes on MG Road near bus stand',
            'description': 'Deep potholes on MG Road causing traffic accidents every morning.',
            'location': 'MG Road',
        })
        second = Complaint.objects.latest('id')
        self.assertEqual(second.possible_duplicate, first)

    def test_gibberish_lands_in_unclassified_queue(self):
        self.client.login(username='test_citizen', password='pw123456')
        self.client.post(reverse('complaints:submit_complaint'), {
            'title': 'zxqvbnm plmokn',
            'description': 'qwertyuiop asdfghjkl zxcvbnm',
            'location': 'Unknown',
        })
        complaint = Complaint.objects.latest('id')
        self.assertIsNone(complaint.category)
        self.assertTrue(complaint.is_unclassified)

    def test_sla_overdue_property(self):
        c = Complaint.objects.create(
            user=self.citizen,
            title='Old unresolved complaint',
            description='Still pending',
            location='Ward 3',
            due_at=timezone.now() - timedelta(hours=5),
            status=Complaint.Status.IN_PROGRESS,
        )
        self.assertTrue(c.is_overdue)

    def test_public_tracking_without_login(self):
        c = Complaint.objects.create(
            user=self.citizen,
            title='Streetlight broken',
            description='Dark road',
            location='Ward 9',
        )
        resp = self.client.get(reverse('complaints:track_lookup'), {'q': c.tracking_id})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, c.tracking_id)

    def test_admin_csv_export(self):
        self.client.login(username='test_admin', password='pw123456')
        resp = self.client.get(reverse('dashboard:export_complaints_csv'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['Content-Type'], 'text/csv')

    def test_admin_panel_and_direct_resolve(self):
        c = Complaint.objects.create(
            user=self.citizen,
            title='Broken streetlight',
            description='Dark street near park',
            location='Ward 7',
            status=Complaint.Status.SUBMITTED,
        )
        self.client.login(username='test_admin', password='pw123456')
        for url_name in [
            'dashboard:admin_dashboard',
            'dashboard:unclassified_queue',
            'dashboard:all_complaints',
            'dashboard:manage_departments',
        ]:
            self.assertEqual(self.client.get(reverse(url_name)).status_code, 200)

        resp = self.client.post(reverse('complaints:complaint_detail', args=[c.pk]), {
            'admin_action': 'update',
            'category': self.elec_cat.pk,
            'status': Complaint.Status.RESOLVED,
            'remark': 'Resolved directly by admin.',
        })
        self.assertEqual(resp.status_code, 302)
        c.refresh_from_db()
        self.assertEqual(c.status, Complaint.Status.RESOLVED)
        self.assertEqual(c.category, self.elec_cat)
        self.assertIsNotNone(c.resolved_at)
