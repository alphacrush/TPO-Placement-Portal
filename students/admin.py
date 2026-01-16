import csv
from django.contrib import admin
from django.utils.html import format_html
from django.http import HttpResponse
from .models import Student, Recruiter, PlacementDrive, JobApplication, Notice, Resume
from django.contrib.admin.models import LogEntry

# --- HELPERS: CUSTOM ACTIONS ---

def export_to_csv(modeladmin, request, queryset):
    """Action to export selected items to CSV"""
    opts = modeladmin.model._meta
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename={opts.verbose_name}.csv'
    writer = csv.writer(response)
    
    fields = [field.name for field in opts.get_fields() if not field.many_to_many and not field.one_to_many]
    writer.writerow(fields)
    
    for obj in queryset:
        writer.writerow([getattr(obj, field) for field in fields])
    return response
export_to_csv.short_description = "Export selected to CSV"

def reset_placement_status(modeladmin, request, queryset):
    """Action to reset placement data"""
    queryset.update(is_placed=False, placed_package=0.0)
    modeladmin.message_user(request, "Selected students marked as Unplaced and package reset to 0.0.")
reset_placement_status.short_description = "Reset Placement Status"

# --- INLINES ---

class JobApplicationInline(admin.TabularInline):
    model = JobApplication
    extra = 0
    fields = ('drive', 'applied_at', 'status')
    readonly_fields = ('applied_at',)
    can_delete = False
    classes = ('collapse',) 

# --- 1. STUDENT ADMIN (FULL CONTROL MODE) ---
@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    # 1. Columns to SHOW
    list_display = ('roll_no', 'full_name', 'branch', 'cgpa', 'is_placed', 'placed_package', 'is_verified', 'is_tpr')
    
    # 2. Columns you can EDIT directly in the list
    list_editable = ('is_placed', 'placed_package', 'is_verified', 'is_tpr')
    
    # 3. Columns you click to open the full profile
    list_display_links = ('roll_no', 'full_name')
    
    # Filters and Search
    list_filter = ('branch', 'is_placed', 'is_verified', 'is_tpr')
    search_fields = ('roll_no', 'full_name', 'email')
    ordering = ('roll_no',)
    actions = [export_to_csv, reset_placement_status]
    inlines = [JobApplicationInline] 
    list_per_page = 20

    fieldsets = (
        ('Identity', {
            'fields': ('profile_pic', 'user', 'roll_no') 
        }),
        ('Personal Details', {
            'fields': (('full_name', 'email'), 'phone')
        }),
        ('Academic Profile', {
            'fields': (('branch', 'cgpa'), ('resume', 'linkedin_url'))
        }),
        ('Placement Control', {
            'fields': ('is_placed', 'placed_package', 'is_verified', 'is_tpr'),
            'classes': ('wide', 'extrapretty'),
        }),
    )

# --- 2. RECRUITER ADMIN (FULL CONTROL MODE) ---
@admin.register(Recruiter)
class RecruiterAdmin(admin.ModelAdmin):
    list_display = ('company_name', 'hr_name', 'hr_email', 'mobile', 'is_approved')
    
    # Enable direct toggle for approval
    list_editable = ('is_approved',)
    
    list_filter = ('is_approved',)
    search_fields = ('company_name', 'hr_name', 'hr_email')
    actions = ['approve_recruiters', export_to_csv]

    def approve_recruiters(self, request, queryset):
        queryset.update(is_approved=True)
    approve_recruiters.short_description = "Approve selected recruiters"

# --- 3. PLACEMENT DRIVE ADMIN (FULL CONTROL MODE) ---
@admin.register(PlacementDrive)
class PlacementDriveAdmin(admin.ModelAdmin):
    list_display = ('company_name', 'job_role', 'ctc', 'drive_date', 'is_verified')
    
    # Enable direct toggle for verification
    list_editable = ('is_verified',)
    
    list_filter = ('is_verified', 'drive_date', 'eligible_branches')
    search_fields = ('company_name', 'job_role')
    date_hierarchy = 'drive_date'
    actions = [export_to_csv]
    inlines = [JobApplicationInline]

# --- 4. JOB APPLICATION ADMIN ---
@admin.register(JobApplication)
class JobApplicationAdmin(admin.ModelAdmin):
    list_display = ('student', 'drive', 'applied_at', 'status') 
    list_editable = ('status',) 
    list_filter = ('status', 'applied_at')
    search_fields = ('student__roll_no', 'student__full_name', 'drive__company_name')
    list_display_links = ('student',) 

# --- 5. OTHERS ---
@admin.register(Notice)
class NoticeAdmin(admin.ModelAdmin):
    list_display = ('title', 'created_at')
    search_fields = ('title',)

@admin.register(Resume)
class ResumeAdmin(admin.ModelAdmin):
    list_display = ('student', 'updated_at')
    search_fields = ('student__roll_no',)




# --- UNLOCK AUDIT LOGS (Recent Actions) ---
@admin.register(LogEntry)
class LogEntryAdmin(admin.ModelAdmin):
    # Columns to show in the list
    list_display = ('action_time', 'user', 'content_type', 'object_repr', 'action_flag', 'change_message')
    
    # Filters sidebar
    list_filter = ('action_time', 'user', 'action_flag')
    
    # Search bar
    search_fields = ('object_repr', 'change_message')
    
    # Date navigation
    date_hierarchy = 'action_time'

    # Allow Deleting logs? -> YES
    def has_delete_permission(self, request, obj=None):
        return True

    # Allow Adding manual logs? -> NO (System generates them)
    def has_add_permission(self, request):
        return False

    # Allow Changing logs? -> NO (History should not be faked)
    def has_change_permission(self, request, obj=None):
        return False
