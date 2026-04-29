from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from myapp.models import Announcement, EmailCampaign

@receiver(post_save, sender=Announcement)
def trigger_reminder_on_save(sender, instance, created, **kwargs):
    if created:
        EmailCampaign.objects.create(
            title="Announcement Update",
            campaign_type="notice",
            message=instance.message_english,
            scheduled_for=timezone.now(),
            is_active=True,
        )
