from django import forms
from django.contrib.auth import get_user_model
from complaints.models import Category, Complaint, Department

User = get_user_model()


class OfficerStatusUpdateForm(forms.Form):
    """Form for department officers to advance complaint status and log a remark."""

    STATUS_CHOICES = [
        (Complaint.Status.ASSIGNED, 'Assigned'),
        (Complaint.Status.IN_PROGRESS, 'In Progress'),
        (Complaint.Status.RESOLVED, 'Resolved'),
    ]

    status = forms.ChoiceField(choices=STATUS_CHOICES)
    remark = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 3, 'placeholder': 'Describe the action taken or next steps...'}),
        required=True,
    )


class AdminAssignForm(forms.Form):
    """Form for admins to manually classify and route an unclassified complaint."""

    category = forms.ModelChoiceField(queryset=Category.objects.select_related('department').all())
    officer = forms.ModelChoiceField(
        queryset=User.objects.filter(role=User.Role.OFFICER).select_related('department'),
        required=False,
    )
    remark = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Optional routing note...'}),
    )


class DepartmentForm(forms.ModelForm):
    class Meta:
        model = Department
        fields = ('name', 'description')


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ('name', 'department')


class OfficerCreateForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'phone', 'department', 'password')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['department'].required = True

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.Role.OFFICER
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
        return user
