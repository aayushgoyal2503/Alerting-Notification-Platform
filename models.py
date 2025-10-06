# models.py
from datetime import datetime
from extensions import db
from sqlalchemy.dialects.sqlite import JSON

class Severity:
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"

class VisibilityType:
    ORG = "ORG"
    TEAM = "TEAM"
    USER = "USER"

class Team(db.Model):
    __tablename__ = "teams"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String, nullable=False)

    def to_dict(self):
        return {"id": self.id, "name": self.name}

class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String, nullable=False)
    team_id = db.Column(db.Integer, db.ForeignKey("teams.id"), nullable=True)
    team = db.relationship("Team", backref="members")

    def to_dict(self):
        return {"id": self.id, "name": self.name, "team_id": self.team_id}

class Alert(db.Model):
    __tablename__ = "alerts"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String, nullable=False)
    message = db.Column(db.String, nullable=False)
    severity = db.Column(db.String, default=Severity.INFO)
    visibility_type = db.Column(db.String, default=VisibilityType.ORG)
    visibility_ids = db.Column(JSON, nullable=True)
    start_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=True)
    reminder_enabled = db.Column(db.Boolean, default=True)
    reminder_frequency_minutes = db.Column(db.Integer, default=120)
    archived = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def is_active(self, now):
        if self.archived:
            return False
        if self.start_at and now < self.start_at:
            return False
        if self.expires_at and now >= self.expires_at:
            return False
        return True

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "message": self.message,
            "severity": self.severity,
            "visibility_type": self.visibility_type,
            "visibility_ids": self.visibility_ids,
            "start_at": self.start_at.isoformat() if self.start_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "reminder_enabled": self.reminder_enabled,
            "reminder_frequency_minutes": self.reminder_frequency_minutes,
            "archived": self.archived,
        }

class NotificationDelivery(db.Model):
    __tablename__ = "notification_deliveries"
    id = db.Column(db.Integer, primary_key=True)
    alert_id = db.Column(db.Integer, db.ForeignKey("alerts.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    channel = db.Column(db.String, default="IN_APP")
    delivered_at = db.Column(db.DateTime, default=datetime.utcnow)
    read_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "alert_id": self.alert_id,
            "user_id": self.user_id,
            "channel": self.channel,
            "delivered_at": self.delivered_at.isoformat() if self.delivered_at else None,
            "read_at": self.read_at.isoformat() if self.read_at else None,
        }

class UserAlertPreference(db.Model):
    __tablename__ = "user_alert_preferences"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    alert_id = db.Column(db.Integer, db.ForeignKey("alerts.id"), nullable=False)
    read = db.Column(db.Boolean, default=False)
    snoozed_until = db.Column(db.Date, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint('user_id', 'alert_id', name='_user_alert_uc'),
    )

    def is_snoozed_today(self, now):
        if not self.snoozed_until:
            return False
        return self.snoozed_until == now.date()

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "alert_id": self.alert_id,
            "read": self.read,
            "snoozed_until": self.snoozed_until.isoformat() if self.snoozed_until else None,
        }
