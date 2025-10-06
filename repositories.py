# repositories.py
from models import Alert, User, Team, NotificationDelivery, UserAlertPreference
from datetime import datetime, timedelta

class AlertRepo:
    def __init__(self, session):
        self.session = session

    def add(self, obj):
        self.session.add(obj)

    def get(self, id):
        return self.session.query(Alert).filter_by(id=id).first()

    def list_all(self):
        return self.session.query(Alert).order_by(Alert.created_at.desc()).all()

    def get_active_alerts(self, now):
        return [a for a in self.list_all() if a.is_active(now) and a.reminder_enabled]

    def commit(self):
        self.session.commit()

class UserRepo:
    def __init__(self, session):
        self.session = session

    def get(self, id):
        return self.session.query(User).filter_by(id=id).first()

    def list_all(self):
        return self.session.query(User).all()

    def list_by_team(self, team_id):
        return self.session.query(User).filter_by(team_id=team_id).all()

class TeamRepo:
    def __init__(self, session):
        self.session = session

    def get(self, id):
        return self.session.query(Team).filter_by(id=id).first()

    def list_all(self):
        return self.session.query(Team).all()

class DeliveryRepo:
    def __init__(self, session):
        self.session = session

    def create(self, alert_id, user_id, channel="IN_APP"):
        d = NotificationDelivery(alert_id=alert_id, user_id=user_id, channel=channel)
        self.session.add(d)
        self.session.commit()
        return d

    def last_delivery_for_user_alert(self, user_id, alert_id):
        return self.session.query(NotificationDelivery).filter_by(user_id=user_id, alert_id=alert_id).order_by(NotificationDelivery.delivered_at.desc()).first()

    def delivered_within(self, alert_id, user_id, minutes, now=None):
        now = now or datetime.utcnow()
        cutoff = now - timedelta(minutes=minutes)
        q = self.session.query(NotificationDelivery).filter(
            NotificationDelivery.alert_id == alert_id,
            NotificationDelivery.user_id == user_id,
            NotificationDelivery.delivered_at >= cutoff
        ).count()
        return q > 0

class PreferenceRepo:
    def __init__(self, session):
        self.session = session

    def get(self, user_id, alert_id):
        return self.session.query(UserAlertPreference).filter_by(user_id=user_id, alert_id=alert_id).first()

    def get_or_create(self, user_id, alert_id):
        p = self.get(user_id, alert_id)
        if p:
            return p
        p = UserAlertPreference(user_id=user_id, alert_id=alert_id)
        self.session.add(p)
        self.session.commit()
        return p

    def commit(self):
        self.session.commit()

    def snoozed_count_for_alert(self, alert_id):
        return self.session.query(UserAlertPreference).filter(UserAlertPreference.alert_id==alert_id, UserAlertPreference.snoozed_until != None).count()
