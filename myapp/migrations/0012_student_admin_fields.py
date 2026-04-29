from django.db import migrations, models
import django.utils.timezone


class Migration(migrations.Migration):

    dependencies = [
        ("myapp", "0011_course"),
    ]

    operations = [
        migrations.AddField(
            model_name="student",
            name="selected_course",
            field=models.CharField(default="python_full_stack", max_length=50),
        ),
        migrations.AddField(
            model_name="student",
            name="fee_total",
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.AddField(
            model_name="student",
            name="notifications_enabled",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="student",
            name="created_at",
            field=models.DateTimeField(default=django.utils.timezone.now),
            preserve_default=False,
        ),
        migrations.AlterField(
            model_name="student",
            name="created_at",
            field=models.DateTimeField(auto_now_add=True),
        ),
    ]
