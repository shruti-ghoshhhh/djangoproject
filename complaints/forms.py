from django import forms
from .models import Complaint, Feedback


class ComplaintSubmitForm(forms.ModelForm):
    """Citizen grievance submission form; category & priority are predicted automatically."""

    class Meta:
        model = Complaint
        fields = ('title', 'description', 'location', 'image')
        widgets = {
            'title': forms.TextInput(attrs={
                'placeholder': 'Brief summary of the issue (e.g., Burst water pipe on Main St)',
            }),
            'description': forms.Textarea(attrs={
                'rows': 4,
                'placeholder': 'Describe the problem in detail, how long it has been happening, and any urgent risks...',
            }),
            'location': forms.TextInput(attrs={
                'placeholder': 'Street, ward, landmark, or neighborhood',
            }),
        }


class FeedbackForm(forms.ModelForm):
    """Citizen feedback form shown after complaint resolution."""

    RATING_CHOICES = [(i, f'{i} Star{"s" if i > 1 else ""}') for i in range(5, 0, -1)]
    rating = forms.ChoiceField(choices=RATING_CHOICES, widget=forms.RadioSelect)

    class Meta:
        model = Feedback
        fields = ('rating', 'comment')
        widgets = {
            'comment': forms.Textarea(attrs={
                'rows': 3,
                'placeholder': 'Share your experience with the resolution...',
            }),
        }
