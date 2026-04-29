
from django.db import models


class Course(models.Model):
    code = models.SlugField(max_length=50, unique=True)
    name = models.CharField(max_length=120, unique=True)
    fee_default = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Student(models.Model):
    COURSE_CHOICES = [
        ("python_full_stack", "Python Full Stack"),
        ("java_full_stack", "Java Full Stack"),
        ("mern_stack", "MERN Stack"),
        ("aiml", "AI / ML"),
        ("data_science", "Data Science"),
    ]

    name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    phone_number = models.CharField(max_length=20, blank=True)
    selected_course = models.CharField(max_length=50, default="python_full_stack")
    status = models.CharField(max_length=50)
    fee_total = models.PositiveIntegerField(default=0)
    fees_paid = models.IntegerField()
    notifications_enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


class Contact(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField()
    subject = models.CharField(max_length=150)
    message = models.TextField()
    submitted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Feedback(models.Model):
    FEEDBACK_TYPE_CHOICES = [
        ("enrollment", "Post Enrollment"),
        ("interaction", "Post Interaction"),
    ]

    student_name = models.CharField(max_length=100)
    student_email = models.EmailField(blank=True)
    subject = models.CharField(max_length=100)
    feedback_type = models.CharField(max_length=20, choices=FEEDBACK_TYPE_CHOICES, default="interaction")
    course_code = models.CharField(max_length=50, blank=True)
    rating = models.PositiveSmallIntegerField(default=5)
    feedback_text = models.TextField()
    sentiment = models.CharField(max_length=20)
    polarity = models.FloatField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.student_name} - {self.subject}"


class Announcement(models.Model):
    message_english = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.message_english[:40]


class EmailCampaign(models.Model):
    DELIVERY_MODE_CHOICES = [
        ("email", "Email Only"),
        ("sms", "SMS Only"),
        ("both", "Email + SMS"),
    ]
    CAMPAIGN_TYPE_CHOICES = [
        ("course_update", "Course Update"),
        ("offer", "Offer"),
        ("notice", "Important Notice"),
    ]

    title = models.CharField(max_length=120)
    message = models.TextField()
    campaign_type = models.CharField(max_length=20, choices=CAMPAIGN_TYPE_CHOICES, default="notice")
    delivery_mode = models.CharField(max_length=10, choices=DELIVERY_MODE_CHOICES, default="both")
    scheduled_for = models.DateTimeField()
    is_active = models.BooleanField(default=True)
    is_sent = models.BooleanField(default=False)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["scheduled_for", "-created_at"]

    def __str__(self):
        return f"{self.title} ({self.campaign_type})"


class EmailNotificationLog(models.Model):
    CHANNEL_CHOICES = [
        ("email", "Email"),
        ("sms", "SMS"),
    ]
    STATUS_CHOICES = [
        ("sent", "Sent"),
        ("failed", "Failed"),
    ]

    campaign = models.ForeignKey(
        EmailCampaign,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="delivery_logs",
    )
    channel = models.CharField(max_length=10, choices=CHANNEL_CHOICES, default="email")
    recipient_email = models.EmailField(blank=True)
    recipient_phone = models.CharField(max_length=20, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    error_message = models.TextField(blank=True)
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-sent_at"]

    def __str__(self):
        return f"{self.recipient_email} - {self.status}"
