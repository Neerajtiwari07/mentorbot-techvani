from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("myapp", "0014_email_campaign_and_log"),
    ]

    operations = [
        migrations.AddField(
            model_name="student",
            name="phone_number",
            field=models.CharField(blank=True, max_length=20),
        ),
        migrations.AddField(
            model_name="emailcampaign",
            name="delivery_mode",
            field=models.CharField(
                choices=[("email", "Email Only"), ("sms", "SMS Only"), ("both", "Email + SMS")],
                default="both",
                max_length=10,
            ),
        ),
        migrations.AddField(
            model_name="emailnotificationlog",
            name="channel",
            field=models.CharField(
                choices=[("email", "Email"), ("sms", "SMS")],
                default="email",
                max_length=10,
            ),
        ),
        migrations.AddField(
            model_name="emailnotificationlog",
            name="recipient_phone",
            field=models.CharField(blank=True, max_length=20),
        ),
        migrations.AlterField(
            model_name="emailnotificationlog",
            name="recipient_email",
            field=models.EmailField(blank=True, max_length=254),
        ),
    ]
