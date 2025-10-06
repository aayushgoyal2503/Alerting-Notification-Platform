# services/scheduler_service.py
from datetime import datetime
from models import VisibilityType

class SchedulerService:
    def __init__(self, alert_repo, alert_service, delivery_service, pref_repo):
        self.alert_repo = alert_repo
        self.alert_service = alert_service
        self.delivery_service = delivery_service
        self.pref_repo = pref_repo

    def trigger(self, now=None):
        now = now or datetime.utcnow()
        sent = []
        alerts = self.alert_repo.get_active_alerts(now)
        for alert in alerts:
            recipients = self.alert_service.compute_recipients(alert)
            for user in recipients:
                pref = self.pref_repo.get_or_create(user.id, alert.id)
                if pref.is_snoozed_today(now):
                    continue
                if self.delivery_service.delivery_repo.delivered_within(alert.id, user.id, alert.reminder_frequency_minutes, now=now):
                    continue
                self.delivery_service.send_in_app(alert, user, now=now)
                sent.append({"alert_id": alert.id, "user_id": user.id})
        return sent
