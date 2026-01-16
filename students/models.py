from django.db import models
from django.contrib.auth.models import User  # <--- ADD THIS LINE

class Student(models.Model):
    # --- Choices for Dropdowns ---
    BRANCH_CHOICES = [
        ('CSE', 'Computer Science'),
        ('IT', 'Information Technology'),
        ('ECE', 'Electronics & Comm'),
        ('EE', 'Electrical Engineering'),
        ('ME', 'Mechanical Engineering'),
        ('CE', 'Civil Engineering'),
        ('AI', 'AI & Data Science'),
    ]

    # --- Personal Info ---
    roll_no = models.CharField(max_length=20, unique=True)
    full_name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    profile_pic = models.ImageField(upload_to='student_pics/', blank=True, null=True)
    # ... inside class Student ...
    resume = models.FileField(upload_to='resumes/', blank=True, null=True, help_text="Upload PDF only")

    # --- Academic Info (Critical for TPO) ---
    branch = models.CharField(max_length=3, choices=BRANCH_CHOICES)
    cgpa = models.DecimalField(max_digits=4, decimal_places=2)  # e.g., 8.75
    active_backlogs = models.IntegerField(default=0)
    
    # --- Skills & Resume ---
    skills = models.TextField(help_text="Separate skills with commas (e.g., Python, SQL)")
    resume_link = models.URLField(blank=True, help_text="Link to Drive/LinkedIn")

    # --- Placement Status ---
    is_placed = models.BooleanField(default=False)
    placed_company = models.CharField(max_length=100, blank=True, null=True)
    # --- NEW FIELD: Stores their current salary ---
    placed_package = models.DecimalField(max_digits=5, decimal_places=2, default=0.0) 
    
    is_verified = models.BooleanField(default=False)

    is_tpr = models.BooleanField(default=False)
    # ...



    is_verified = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.roll_no} - {self.full_name}"
    


class Recruiter(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    company_name = models.CharField(max_length=100)
    hr_name = models.CharField(max_length=100)
    hr_email = models.EmailField()
    mobile = models.CharField(max_length=15)
    company_website = models.URLField(blank=True)
    is_approved = models.BooleanField(default=False)  # TPO must approve them first

    def __str__(self):
        return self.company_name



# ... (Student class is above this)

# In students/models.py

class PlacementDrive(models.Model):
    # Link to Recruiter (Optional, for manual TPO posts)
    recruiter = models.ForeignKey(Recruiter, on_delete=models.SET_NULL, null=True, blank=True)
    
    company_name = models.CharField(max_length=100)
    company_logo = models.ImageField(upload_to='company_logos/', blank=True, null=True)
    job_role = models.CharField(max_length=100)
    ctc = models.DecimalField(max_digits=5, decimal_places=2, help_text="CTC in LPA")
    eligible_branches = models.CharField(max_length=200, help_text="e.g. CSE, IT, ECE")
    
    # --- CRITERIA FIELDS (These were missing/mismatched) ---
    criteria_10th = models.FloatField(default=60.0, help_text="Min % in 10th")
    criteria_12th = models.FloatField(default=60.0, help_text="Min % in 12th")
    min_cgpa = models.FloatField(default=6.0, help_text="Min CGPA")

    drive_date = models.DateField()
    last_date = models.DateField()
    description = models.TextField()
    is_verified = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.company_name} - {self.job_role}"


# ... (Student and PlacementDrive are above)

class JobApplication(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    drive = models.ForeignKey(PlacementDrive, on_delete=models.CASCADE)
    applied_at = models.DateTimeField(auto_now_add=True)
    
    # Status Tracking
    STATUS_CHOICES = [
        ('APPLIED', 'Applied'),
        ('SHORTLISTED', 'Shortlisted'),
        ('SELECTED', 'Selected'),
        ('REJECTED', 'Rejected'),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='APPLIED')

    # --- NEW FIELD: Notification Tracker ---
    is_seen = models.BooleanField(default=True)  # True = Student has seen it
    is_present = models.BooleanField(default=False) # Marked by TPR on interview day

    def __str__(self):
        return f"{self.student.full_name} -> {self.drive.company_name}"



class Notice(models.Model):
    title = models.CharField(max_length=200)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title
    


class Resume(models.Model):
    # FIXED: Added related_name='resume_builder' to avoid error
    student = models.OneToOneField(Student, on_delete=models.CASCADE, related_name='resume_builder')
    
    objective = models.TextField(help_text="Career Objective")
    technical_skills = models.TextField(help_text="e.g. Python, Django, Java, SQL")
    project_1_title = models.CharField(max_length=100)
    project_1_desc = models.TextField()
    project_2_title = models.CharField(max_length=100, blank=True)
    project_2_desc = models.TextField(blank=True)
    achievements = models.TextField(help_text="Awards, Hackathons, etc.")
    hobbies = models.TextField()
    
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Resume of {self.student.full_name}"



# --- ADD TO students/models.py ---

class StudentQuery(models.Model):
    CATEGORY_CHOICES = [
        ('Profile', 'Profile Correction'),
        ('Placement', 'Placement Drive Issue'),
        ('Technical', 'Website/Login Issue'),
        ('Other', 'Other'),
    ]
    
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES)
    subject = models.CharField(max_length=200)
    message = models.TextField()
    
    # Admin Side
    admin_reply = models.TextField(blank=True, null=True)
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.student.roll_no} - {self.subject}"