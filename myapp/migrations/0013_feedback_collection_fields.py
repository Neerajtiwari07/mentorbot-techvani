from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("myapp", "0012_student_admin_fields"),
    ]

    operations = [
        migrations.AddField(
            model_name="feedback",
            name="course_code",
            field=models.CharField(blank=True, max_length=50),
        ),
        migrations.AddField(
            model_name="feedback",
            name="feedback_type",
            field=models.CharField(
                choices=[("enrollment", "Post Enrollment"), ("interaction", "Post Interaction")],
                default="interaction",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="feedback",
            name="rating",
            field=models.PositiveSmallIntegerField(default=5),
        ),
        migrations.AddField(
            model_name="feedback",
            name="student_email",
            field=models.EmailField(blank=True, max_length=254),
        ),
    ]
