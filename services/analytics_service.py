# services/analytics_service.py
from collections import Counter
from models import NotificationDelivery

class AnalyticsService:
    def __init__(self, alert_repo, delivery_repo, pref_repo):
        self.alert_repo = alert_repo
        self.delivery_repo = delivery_repo
        self.pref_repo = pref_repo

    def summary(self):
        alerts = self.alert_repo.list_all()
        total_alerts = len(alerts)
        by_sev = Counter([a.severity for a in alerts])

        session = self.delivery_repo.session
        delivered_count = session.query(NotificationDelivery).count()
        read_count = session.query(NotificationDelivery).filter(NotificationDelivery.read_at != None).count()

        snoozed = []
        for a in alerts:
            snoozed.append({"alert_id": a.id, "snoozed": self.pref_repo.snoozed_count_for_alert(a.id)})

        return {
            "total_alerts": total_alerts,
            "by_severity": dict(by_sev),
            "delivered": delivered_count,
            "read": read_count,
            "snoozed_counts": snoozed
        }

    def alert_metrics(self, alert_id):
        alert = self.alert_repo.get(alert_id)
        if not alert:
            return None

        session = self.delivery_repo.session
        delivered_count = session.query(NotificationDelivery).filter(NotificationDelivery.alert_id == alert_id).count()
        read_count = session.query(NotificationDelivery).filter(NotificationDelivery.alert_id == alert_id, NotificationDelivery.read_at != None).count()
        snoozed_count = self.pref_repo.snoozed_count_for_alert(alert_id)
        recipients_q = session.query(NotificationDelivery.user_id).filter(NotificationDelivery.alert_id == alert_id).distinct().count()

        return {
            "alert_id": alert_id,
            "delivered_count": delivered_count,
            "read_count": read_count,
            "snoozed_count": snoozed_count,
            "known_recipients_count_from_deliveries": recipients_q
        }
