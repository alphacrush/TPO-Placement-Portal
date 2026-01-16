import csv
import io
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.forms import AuthenticationForm
from django.db.models import Count, Q
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger

# Import your models
from .models import Student, Recruiter, PlacementDrive, JobApplication, Notice, StudentQuery, Resume

# --- 1. LANDING PAGE ---
def landing_page(request):
    return render(request, 'landing.html')

# --- 2. LOGIN VIEW ---
def login_user(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            
            if user.is_superuser:
                return redirect('home')
            elif Recruiter.objects.filter(user=user).exists():
                return redirect('recruiter_dashboard')
            else:
                return redirect('home')
        else:
            messages.error(request, "Invalid username or password.")
    
    return render(request, 'registration/login.html')

# --- 3. LOGOUT VIEW ---
def logout_user(request):
    logout(request)
    messages.success(request, "Logged out successfully.")
    return redirect('landing_page')

# --- 4. HOME DASHBOARD ---
@login_required
def home(request):
    # 1. CHECK RECRUITER
    if Recruiter.objects.filter(user=request.user).exists():
        return redirect('recruiter_dashboard')

    # 2. GLOBAL STATS
    all_students_qs = Student.objects.all()
    total_students = all_students_qs.count()
    placed_count = all_students_qs.filter(is_placed=True).count()
    unplaced_count = total_students - placed_count
    
    # Analytics
    branch_stats = all_students_qs.filter(is_placed=True).values('branch').annotate(count=Count('branch'))
    branch_names = [item['branch'] for item in branch_stats]
    branch_counts = [item['count'] for item in branch_stats]

    # 3. DRIVES & NOTICES
    notices = Notice.objects.order_by('-created_at')[:5]
    drives = PlacementDrive.objects.filter(is_verified=True).order_by('-drive_date')

    # --- 4. ADMIN: FETCH PENDING ITEMS ---
    pending_drives = None
    pending_recruiters = None
    
    if request.user.is_superuser:
        pending_drives = PlacementDrive.objects.filter(is_verified=False).order_by('-id')
        pending_recruiters = Recruiter.objects.filter(is_approved=False).order_by('-id')

    # 5. CURRENT STUDENT PROFILE
    current_student = None
    if not request.user.is_superuser:
        try:
            current_student = Student.objects.get(roll_no=request.user.username)
        except Student.DoesNotExist:
            pass

    context = {
        'current_student': current_student,
        'drives': drives,
        'pending_drives': pending_drives,      
        'pending_recruiters': pending_recruiters,
        'notices': notices,
        'placed_count': placed_count,
        'unplaced_count': unplaced_count,
        'branch_names': branch_names,
        'branch_counts': branch_counts,
    }
    return render(request, 'home.html', context)

# --- 5. REGISTER STUDENT ---
def register_student(request):
    if request.method == 'POST':
        roll_no = request.POST['roll_no']
        full_name = request.POST['full_name']
        email = request.POST['email']
        password = request.POST['password']
        confirm_pass = request.POST['confirm_password']

        if password != confirm_pass:
            messages.error(request, "Passwords do not match!")
            return render(request, 'register.html')
        
        if User.objects.filter(username=roll_no).exists():
            messages.error(request, "Roll Number already registered.")
            return render(request, 'register.html')

        user = User.objects.create_user(username=roll_no, email=email, password=password)
        user.first_name = full_name
        user.save()

        Student.objects.create(
            roll_no=roll_no,
            full_name=full_name,
            email=email,
            resume=request.FILES.get('resume'),
            branch='CSE', # Default
            cgpa=0.0
        )

        messages.success(request, "Account created! Please Log In.")
        return redirect('login')

    return render(request, 'register.html')

# --- 6. MY APPLICATIONS ---
@login_required
def my_applications(request):
    try:
        student = Student.objects.get(roll_no=request.user.username)
        applications = JobApplication.objects.filter(student=student).order_by('-applied_at')
    except Student.DoesNotExist:
        messages.error(request, "Student profile missing.")
        return redirect('home')

    return render(request, 'my_applications.html', {'applications': applications})

# --- 7. DRIVE DETAIL ---
@login_required
def drive_detail(request, drive_id):
    drive = get_object_or_404(PlacementDrive, id=drive_id)
    
    context = {
        'drive': drive,
        'has_applied': False,
        'can_apply': True,
        'block_reason': '',
        'applications': None
    }

    # IF ADMIN: Fetch all applications
    if request.user.is_superuser:
        context['applications'] = JobApplication.objects.filter(drive=drive).select_related('student')
    
    # IF STUDENT: Check eligibility
    else:
        try:
            # FIX: Use 'roll_no' instead of 'user' to find the student
            student = Student.objects.get(roll_no=request.user.username)
            
            context['has_applied'] = JobApplication.objects.filter(drive=drive, student=student).exists()
            
            if request.method == 'POST':
                if not context['has_applied']:
                    JobApplication.objects.create(drive=drive, student=student)
                    messages.success(request, f"Successfully applied for {drive.job_role}!")
                    return redirect('drive_detail', drive_id=drive.id)
        
        except Student.DoesNotExist:
            # If the logged-in user isn't a student (or data is missing), just show the page without apply button
            pass

    return render(request, 'drive_detail.html', context)

# --- 8. EXPORT JOB APPLICANTS (CSV) ---
@login_required
def export_job_applicants(request, drive_id):
    if not request.user.is_superuser:
        return redirect('home')

    drive = get_object_or_404(PlacementDrive, id=drive_id)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{drive.company_name}_{drive.job_role}_Applicants.csv"'

    writer = csv.writer(response)
    writer.writerow(['Roll No', 'Full Name', 'Email', 'Phone', 'Branch', 'CGPA', '10th %', '12th %', 'Applied At'])

    applications = JobApplication.objects.filter(drive=drive).select_related('student')
    for app in applications:
        st = app.student
        writer.writerow([
            st.roll_no, st.full_name, st.email, st.phone, 
            st.branch, st.cgpa, st.tenth_marks, st.twelfth_marks, 
            app.applied_at.strftime("%Y-%m-%d %H:%M")
        ])

    return response

# --- 9. RECRUITER REGISTRATION ---
def recruiter_register(request):
    if request.method == 'POST':
        company_name = request.POST['company_name']
        hr_name = request.POST['hr_name']
        email = request.POST['email']
        password = request.POST['password']
        mobile = request.POST['mobile']

        if User.objects.filter(username=email).exists():
            messages.error(request, "Email already registered")
            return redirect('recruiter_register')

        user = User.objects.create_user(username=email, email=email, password=password)
        Recruiter.objects.create(
            user=user, company_name=company_name, hr_name=hr_name,
            hr_email=email, mobile=mobile
        )
        messages.success(request, "Registration successful! Wait for TPO approval.")
        return redirect('login')

    return render(request, 'recruiter_register.html')

# --- 10. RECRUITER DASHBOARD ---
@login_required
def recruiter_dashboard(request):
    try:
        recruiter = Recruiter.objects.get(user=request.user)
    except Recruiter.DoesNotExist:
        return redirect('home')

    # --- SECURITY CHECK: BLOCK ACCESS IF NOT APPROVED ---
    if not recruiter.is_approved:
        return render(request, 'recruiter_pending.html') 
    # --------------------------------------------------

    my_drives = PlacementDrive.objects.filter(recruiter=recruiter).order_by('-drive_date')
    context = {
        'recruiter': recruiter,
        'drives': my_drives,
        'total_jobs': my_drives.count(),
        'total_applicants': JobApplication.objects.filter(drive__recruiter=recruiter).count()
    }
    return render(request, 'recruiter_dashboard.html', context)

# --- 11. RECRUITER POST JOB ---
@login_required
def recruiter_post_job(request):
    try:
        recruiter = Recruiter.objects.get(user=request.user)
    except Recruiter.DoesNotExist:
        return redirect('home')

    if not recruiter.is_approved:
        messages.warning(request, "Account not approved yet.")
        return redirect('recruiter_dashboard')

    if request.method == 'POST':
        PlacementDrive.objects.create(
            recruiter=recruiter,
            company_name=recruiter.company_name,
            company_logo=request.FILES.get('company_logo'),
            job_role=request.POST['job_role'],
            ctc=request.POST['ctc'],
            eligible_branches=request.POST['branches'],
            min_cgpa=request.POST['cgpa'],
            drive_date=request.POST['drive_date'],
            last_date=request.POST['last_date'],
            description=request.POST['description'],
            is_verified=False
        )
        messages.success(request, "Job posted! Waiting for TPO verification.")
        return redirect('recruiter_dashboard')

    return render(request, 'recruiter_post_job.html')


# --- 12. MANAGE RECRUITERS (Admin) ---
@login_required
def manage_recruiters(request):
    if not request.user.is_superuser: return redirect('home')
    
    recruiters = Recruiter.objects.all().order_by('-id')
    
    if request.method == 'POST':
        rec_id = request.POST.get('rec_id')
        action = request.POST.get('action')
        rec = get_object_or_404(Recruiter, id=rec_id)
        
        if action == 'APPROVE':
            rec.is_approved = True
            rec.save()
            messages.success(request, "Recruiter Approved.")
        elif action == 'DELETE':
            rec.user.delete()
            messages.success(request, "Recruiter Deleted.")
            
        return redirect('manage_recruiters')

    return render(request, 'manage_recruiters.html', {'recruiters': recruiters})

# --- 13. VERIFY RECRUITER & JOB (Admin Actions) ---
@login_required
def verify_recruiter(request, recruiter_id):
    if not request.user.is_superuser: return redirect('home')
    rec = get_object_or_404(Recruiter, id=recruiter_id)
    rec.is_approved = True
    rec.save()
    return redirect('manage_recruiters')

@login_required
def verify_job(request, drive_id):
    if not request.user.is_superuser: return redirect('home')
    drive = get_object_or_404(PlacementDrive, id=drive_id)
    drive.is_verified = True
    drive.save()
    messages.success(request, "Job Verified and Live!")
    return redirect('home')

# --- 14. IMPORT STUDENTS (Admin) ---
@login_required
def import_students(request):
    if not request.user.is_superuser: return redirect('home')

    if request.method == "POST":
        try:
            csv_file = request.FILES['file']
            data_set = csv_file.read().decode('UTF-8')
            io_string = io.StringIO(data_set)
            next(io_string) 
            
            count = 0
            for column in csv.reader(io_string, delimiter=','):
                roll = column[0].strip()
                name = column[1].strip()
                email = column[2].strip()
                branch = column[3].strip()
                cgpa = column[4].strip()

                if not User.objects.filter(username=roll).exists():
                    User.objects.create_user(username=roll, email=email, password='jec12345', first_name=name)
                    Student.objects.create(roll_no=roll, full_name=name, email=email, branch=branch, cgpa=float(cgpa))
                    count += 1
            
            messages.success(request, f"Imported {count} students.")
        except Exception as e:
            messages.error(request, f"Error: {e}")
            
    return render(request, 'import_students.html')

# --- 15. MANAGE STUDENTS (Admin - Search/Filter/Actions) ---
@login_required
def manage_students(request):
    if not request.user.is_superuser: return redirect('home')

    students_list = Student.objects.all().order_by('roll_no')
    
    # Search
    search_query = request.GET.get('q', '')
    if search_query:
        students_list = students_list.filter(
            Q(full_name__icontains=search_query) | 
            Q(roll_no__icontains=search_query) |
            Q(branch__icontains=search_query)
        )
    
    # Pagination
    paginator = Paginator(students_list, 20)
    page = request.GET.get('page')
    try:
        students = paginator.page(page)
    except PageNotAnInteger:
        students = paginator.page(1)
    except EmptyPage:
        students = paginator.page(paginator.num_pages)
        
    context = {
        'students': students,
        'search_query': search_query,
    }
    return render(request, 'manage_students.html', context)

# --- 16. MANAGE STUDENTS ACTIONS (Verify, TPR, Delete) ---
@login_required
def toggle_verification(request, student_id):
    if not request.user.is_superuser: return redirect('home')
    student = get_object_or_404(Student, id=student_id)
    student.is_verified = not student.is_verified
    student.save()
    messages.success(request, f"Verification status changed for {student.roll_no}.")
    return redirect('manage_students')

@login_required
def toggle_tpr(request, student_id):
    if not request.user.is_superuser: return redirect('home')
    student = get_object_or_404(Student, id=student_id)
    student.is_tpr = not student.is_tpr
    student.save()
    status = "promoted to TPR" if student.is_tpr else "removed from TPR"
    messages.info(request, f"{student.roll_no} {status}.")
    return redirect('manage_students')

@login_required
def delete_student(request, student_id):
    if not request.user.is_superuser: return redirect('home')
    student = get_object_or_404(Student, id=student_id)
    user = student.user
    student.delete()
    user.delete()
    messages.error(request, "Student account deleted permanently.")
    return redirect('manage_students')

@login_required
def admin_edit_student(request, student_id):
    if not request.user.is_superuser: return redirect('home')
    student = get_object_or_404(Student, id=student_id)
    
    if request.method == 'POST':
        student.full_name = request.POST.get('full_name')
        student.branch = request.POST.get('branch')
        student.cgpa = request.POST.get('cgpa')
        student.save()
        messages.success(request, f"Updated details for {student.full_name}")
        return redirect('manage_students')
        
    return render(request, 'admin_edit_student.html', {'student': student})


# --- ADMIN POST JOB (Fixed) ---
@login_required
def admin_post_job(request):
    # Security: Only Admin
    if not request.user.is_superuser:
        return redirect('home')

    # Fetch all approved recruiters for the dropdown
    recruiters = Recruiter.objects.filter(is_approved=True)

    if request.method == 'POST':
        recruiter_id = request.POST.get('recruiter_id')
        job_role = request.POST.get('job_role')
        ctc = request.POST.get('ctc')
        
        # --- SAFE DATE HANDLING ---
        d_date = request.POST.get('drive_date')
        l_date = request.POST.get('last_date')
        
        # SAFETY FIX: If last_date is missing/empty, use drive_date automatically
        if not l_date:
            l_date = d_date
        # --------------------------

        recruiter = get_object_or_404(Recruiter, id=recruiter_id)
        
        PlacementDrive.objects.create(
            recruiter=recruiter,
            job_role=job_role,
            ctc=ctc,
            drive_date=d_date,
            last_date=l_date, # Now guaranteed to have a value
            
            criteria_10th=request.POST.get('criteria_10th', 60),
            criteria_12th=request.POST.get('criteria_12th', 60),
            min_cgpa=request.POST.get('criteria_cgpa', 7.0),
            
            description=request.POST.get('description', ''),
            is_verified=True 
        )
        
        messages.success(request, f"Job Posted Successfully for {recruiter.company_name}!")
        return redirect('home')

    return render(request, 'admin_post_job.html', {'recruiters': recruiters})

# --- 17. RECRUITER ACTIONS (Recruiter View) ---
@login_required
def drive_applicants(request, drive_id):
    drive = get_object_or_404(PlacementDrive, id=drive_id)
    
    if not request.user.is_superuser and drive.recruiter.user != request.user:
        return redirect('recruiter_dashboard')

    applicants = JobApplication.objects.filter(drive=drive).order_by('-applied_at')

    if request.method == 'POST':
        app_id = request.POST.get('app_id')
        status = request.POST.get('status')
        app = get_object_or_404(JobApplication, id=app_id)
        app.status = status
        app.save()
        
        if status == 'SELECTED':
            student = app.student
            student.is_placed = True
            student.save()
            
        messages.success(request, "Status Updated")
        return redirect('drive_applicants', drive_id=drive.id)

    return render(request, 'drive_applicants.html', {'drive': drive, 'applicants': applicants})

# --- 18. ADD NOTICE (Admin) ---
@login_required
def add_notice(request):
    # Security: Only Admin
    if not request.user.is_superuser:
        return redirect('home')

    if request.method == 'POST':
        title = request.POST.get('title')
        content = request.POST.get('content')
        
        if title and content:
            Notice.objects.create(title=title, content=content)
            messages.success(request, "Notice posted successfully!")
            return redirect('add_notice')
        else:
            messages.error(request, "Title and Content are required.")

    # Fetch all notices
    notices = Notice.objects.all().order_by('-created_at')

    return render(request, 'add_notice.html', {'notices': notices})

@login_required
def delete_notice(request, notice_id):
    if not request.user.is_superuser:
        return redirect('home')
        
    notice = get_object_or_404(Notice, id=notice_id)
    notice.delete()
    messages.success(request, "Notice deleted successfully.")
    return redirect('add_notice')

# --- 19. EDIT PROFILE (Student) ---
@login_required
def edit_profile(request):
    student = get_object_or_404(Student, roll_no=request.user.username)

    if request.method == 'POST':
        user = request.user
        user.first_name = request.POST.get('first_name')
        user.last_name = request.POST.get('last_name')
        user.save()
        
        student.phone = request.POST.get('phone')
        student.linkedin_url = request.POST.get('linkedin')
        student.full_name = f"{user.first_name} {user.last_name}".strip()
        
        if request.POST.get('remove_photo') == 'true':
            student.profile_pic = None
        
        if 'profile_pic' in request.FILES:
            student.profile_pic = request.FILES['profile_pic']
            
        student.save()
        messages.success(request, "Profile updated successfully!")
        return redirect('home')
        
    return render(request, 'edit_profile.html', {'student': student})

# --- 20. RESUME BUILDER ---
@login_required
def resume_builder(request):
    try:
        student = Student.objects.get(roll_no=request.user.username)
        resume, created = Resume.objects.get_or_create(student=student)

    except Student.DoesNotExist:
        messages.error(request, "Student profile not found.")
        return redirect('home')
    except Exception as e:
        messages.error(request, f"Error loading resume: {e}")
        return redirect('home')

    if request.method == 'POST':
        resume.objective = request.POST.get('objective')
        resume.technical_skills = request.POST.get('skills')
        resume.achievements = request.POST.get('achievements')
        resume.save()
        messages.success(request, "Resume Saved Successfully")
        return redirect('resume_builder')

    return render(request, 'resume_builder.html', {'resume': resume})

@login_required
def standard_resume_template(request):
    try:
        student = Student.objects.get(roll_no=request.user.username)
        resume = Resume.objects.filter(student=student).first()
    except Student.DoesNotExist:
        return redirect('home')

    return render(request, 'resume_print.html', {'student': student, 'resume': resume})

# --- 21. TPR & ATTENDANCE ---
@login_required
def tpr_dashboard(request):
    try:
        student = Student.objects.get(roll_no=request.user.username)
        if not student.is_tpr:
            return redirect('home')
    except:
        return redirect('home')

    queries = StudentQuery.objects.all().order_by('-created_at')

    context = {
        'queries': queries,
    }
    return render(request, 'tpr_dashboard.html', context)

@login_required
def tpr_drives(request):
    student = get_object_or_404(Student, roll_no=request.user.username)
    if not student.is_tpr:
        messages.error(request, "Access Denied: You are not a Student Coordinator.")
        return redirect('home')

    drives = PlacementDrive.objects.all().order_by('-drive_date')
    return render(request, 'tpr_drives.html', {'drives': drives})

@login_required
def mark_attendance(request):
    students = Student.objects.all().order_by('roll_no')
    branches = Student.objects.values_list('branch', flat=True).distinct()
    
    selected_branch = request.GET.get('branch')
    if selected_branch and selected_branch != 'All':
        students = students.filter(branch=selected_branch)

    search_query = request.GET.get('q')
    if search_query:
        students = students.filter(
            Q(full_name__icontains=search_query) | 
            Q(roll_no__icontains=search_query)
        )

    if request.method == 'POST':
        messages.success(request, f"Attendance marked for {students.count()} students!")
        return redirect('tpr_dashboard')

    context = {
        'students': students,
        'branches': branches,
        'selected_branch': selected_branch,
        'search_query': search_query,
    }
    return render(request, 'tpr_attendence.html', context)

@login_required
def tpr_mark_attendance(request, drive_id):
    return render(request, 'tpr_attendence.html')

@login_required
def student_queries(request):
    try:
        student = Student.objects.get(roll_no=request.user.username)
    except Student.DoesNotExist:
        return redirect('home')

    if request.method == 'POST':
        category = request.POST.get('category')
        subject = request.POST.get('subject')
        message = request.POST.get('message')
        
        if category and subject and message:
            StudentQuery.objects.create(
                student=student,
                category=category,
                subject=subject,
                message=message
            )
            messages.success(request, "Query submitted successfully! TPO will reply soon.")
            return redirect('student_queries')
        else:
            messages.error(request, "All fields are required.")

    queries = StudentQuery.objects.filter(student=student).order_by('-created_at')
    return render(request, 'student_queries.html', {'queries': queries})

@login_required
def manage_queries(request):
    # --- 1. SECURITY CHECK (Allow Admin OR TPR) ---
    is_authorized = False
    
    if request.user.is_superuser:
        is_authorized = True
    else:
        try:
            student = Student.objects.get(roll_no=request.user.username)
            if student.is_tpr:
                is_authorized = True
        except Student.DoesNotExist:
            pass

    if not is_authorized:
        messages.error(request, "Access Denied: You do not have permission.")
        return redirect('home')

    # --- 2. HANDLE REPLY (POST) ---
    if request.method == 'POST':
        query_id = request.POST.get('query_id')
        reply = request.POST.get('reply')
        
        query = get_object_or_404(StudentQuery, id=query_id)
        query.admin_reply = reply
        query.is_resolved = True
        query.save()
        
        responder = "Admin" if request.user.is_superuser else "TPR Team"
        messages.success(request, f"Reply sent successfully by {responder}.")
        return redirect('manage_queries')

    # --- 3. FETCH DATA ---
    queries = StudentQuery.objects.all().select_related('student').order_by('is_resolved', '-created_at')
    
    return render(request, 'manage_queries.html', {'queries': queries})

@login_required
def verify_student(request, student_id):
    if not request.user.is_superuser: return redirect('home')
    student = get_object_or_404(Student, id=student_id)
    student.is_verified = True
    student.save()
    messages.success(request, f"Verified {student.full_name}")
    return redirect('home')

@login_required
def export_applicants(request, drive_id):
    if not request.user.is_superuser:
        try:
            recruiter = Recruiter.objects.get(user=request.user)
            drive = get_object_or_404(PlacementDrive, id=drive_id, recruiter=recruiter)
        except:
            return redirect('home')
    else:
        drive = get_object_or_404(PlacementDrive, id=drive_id)

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{drive.company_name}_Applicants.csv"'
    
    writer = csv.writer(response)
    writer.writerow(['Roll No', 'Name', 'Email', 'Branch', 'CGPA', 'Status'])
    
    for app in JobApplication.objects.filter(drive=drive):
        writer.writerow([app.student.roll_no, app.student.full_name, app.student.email, app.student.branch, app.student.cgpa, app.status])
        
    return response

def terms_conditions(request):
    return render(request, 'legal/terms.html')

def privacy_policy(request):
    return render(request, 'legal/privacy.html')

@login_required
def approve_recruiter(request, recruiter_id):
    if not request.user.is_superuser:
        return redirect('home')
        
    recruiter = get_object_or_404(Recruiter, id=recruiter_id)
    recruiter.is_approved = True
    recruiter.save()
    
    messages.success(request, f"Approved {recruiter.company_name} successfully!")
    return redirect('manage_recruiters')

@login_required
def delete_recruiter(request, recruiter_id):
    if not request.user.is_superuser:
        return redirect('home')
        
    recruiter = get_object_or_404(Recruiter, id=recruiter_id)
    company_name = recruiter.company_name
    
    if recruiter.user:
        recruiter.user.delete()
    else:
        recruiter.delete()
        
    messages.error(request, f"Rejected/Deleted {company_name}.")
    return redirect('manage_recruiters')

@login_required
def help_desk_chat(request, query_id):
    is_authorized = False
    if request.user.is_superuser:
        is_authorized = True
    else:
        try:
            student = Student.objects.get(roll_no=request.user.username)
            if student.is_tpr:
                is_authorized = True
        except Student.DoesNotExist:
            pass

    if not is_authorized:
        messages.error(request, "Access Denied")
        return redirect('home')

    query = get_object_or_404(StudentQuery, id=query_id)

    if request.method == 'POST':
        reply_text = request.POST.get('reply')
        if reply_text:
            query.admin_reply = reply_text
            query.is_resolved = True
            query.save()
            messages.success(request, "Reply sent successfully.")
            return redirect('help_desk_chat', query_id=query.id)

    return render(request, 'help_desk_chat.html', {'query': query})