from django.contrib import admin
from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from students import views

urlpatterns = [
    # --- CUSTOM ADMIN PATHS ---
    path('admin/manage-students/', views.manage_students, name='manage_students'),
    path('admin/student/edit/<int:student_id>/', views.admin_edit_student, name='admin_edit_student'),

    # --- STANDARD DJANGO ADMIN (Must be 'admin/') ---
    path('admin/', admin.site.urls),

    # 1. LANDING & AUTH
    path('', views.landing_page, name='landing_page'),
    path('login/', views.login_user, name='login'),
    path('logout/', views.logout_user, name='logout'),
    path('register/student/', views.register_student, name='register_student'),
    
    # 2. DASHBOARD
    path('dashboard/', views.home, name='home'),
    path('profile/edit/', views.edit_profile, name='edit_profile'),

    # 3. JOBS & APPLICATIONS
    path('drive/<int:drive_id>/', views.drive_detail, name='drive_detail'),
    path('my-applications/', views.my_applications, name='my_applications'),
    path('drive/<int:drive_id>/export/', views.export_job_applicants, name='export_job_applicants'),

    # 4. RECRUITER MODULE
    path('register/recruiter/', views.recruiter_register, name='recruiter_register'),
    path('recruiter/dashboard/', views.recruiter_dashboard, name='recruiter_dashboard'),
    path('recruiter/post-job/', views.recruiter_post_job, name='recruiter_post_job'),
    path('recruiter/drive/<int:drive_id>/applicants/', views.drive_applicants, name='drive_applicants'),

    # 5. ADMIN / TPO TOOLS
    path('manage-recruiters/', views.manage_recruiters, name='manage_recruiters'),
    path('verify-recruiter/<int:recruiter_id>/', views.verify_recruiter, name='verify_recruiter'),
    path('verify-job/<int:drive_id>/', views.verify_job, name='verify_job'),
    path('import-students/', views.import_students, name='import_students'),
    
    # Notice & Deletion
    path('add-notice/', views.add_notice, name='add_notice'),
    path('notice/delete/<int:notice_id>/', views.delete_notice, name='delete_notice'),
    
    # FIXED: Renamed to 'manage/' to avoid conflict
    path('manage/post-job/', views.admin_post_job, name='admin_post_job'),
    
    # Action Buttons
    path('manage/student/<int:student_id>/verify/', views.toggle_verification, name='toggle_verification'),
    path('manage/student/<int:student_id>/tpr/', views.toggle_tpr, name='toggle_tpr'),
    path('manage/student/<int:student_id>/delete/', views.delete_student, name='delete_student'),
    
   # 1. Student View (Submit query)
    path('help-desk/', views.student_queries, name='student_queries'),

    # 2. Admin List View (The page in your screenshot)
    path('manage/help-desk/', views.manage_queries, name='manage_queries'),

    # 3. NEW: Admin Chat/Reply View (Requires ID)
    path('manage/help-desk/<int:query_id>/', views.help_desk_chat, name='help_desk_chat'),

    # 6. COORDINATOR (TPR)
    path('tpr/drives/', views.tpr_drives, name='tpr_drives'),
    path('tpr/dashboard/', views.tpr_dashboard, name='tpr_dashboard'),
    path('tpr/attendance/', views.mark_attendance, name='mark_attendance'), 
    path('tpr/mark-attendance/<int:drive_id>/', views.tpr_mark_attendance, name='tpr_mark_attendance'),
    
    # 7. EXTRAS
    path('resume/builder/', views.resume_builder, name='resume_builder'),
    path('resume/template/', views.standard_resume_template, name='standard_resume_template'),
    path('terms-and-conditions/', views.terms_conditions, name='terms'),
    path('privacy-policy/', views.privacy_policy, name='privacy'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)