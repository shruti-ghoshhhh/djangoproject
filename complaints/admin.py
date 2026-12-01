from django.contrib import admin
from .models import Category, Complaint, ComplaintUpdate, Department, Feedback


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'description')
    search_fields = ('name',)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'department')
    list_filter = ('department',)
    search_fields = ('name',)


class ComplaintUpdateInline(admin.TabularInline):
    model = ComplaintUpdate
    extra = 0
    readonly_fields = ('timestamp',)


@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'title',
        'user',
        'category',
        'department',
        'priority',
        'status',
        'confidence',
        'created_at',
    )
    list_filter = ('status', 'priority', 'department', 'category')
    search_fields = ('title', 'description', 'location', 'user__username')
    inlines = [ComplaintUpdateInline]


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ('complaint', 'rating', 'created_at')
    list_filter = ('rating',)
