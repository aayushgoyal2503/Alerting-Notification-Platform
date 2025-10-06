# services/alert_service.py
from models import VisibilityType
from datetime import datetime

class AlertService:
    def __init__(self, alert_repo, user_repo, team_repo):
        self.alert_repo = alert_repo
        self.user_repo = user_repo
        self.team_repo = team_repo

    def compute_recipients(self, alert):
        vt = alert.visibility_type
        if vt == VisibilityType.ORG:
            return self.user_repo.list_all()
        elif vt == VisibilityType.TEAM:
            ids = alert.visibility_ids or []
            users = []
            for tid in ids:
                users.extend(self.user_repo.list_by_team(tid))
            uniq = {u.id: u for u in users}
            return list(uniq.values())
        elif vt == VisibilityType.USER:
            ids = alert.visibility_ids or []
            users = []
            for uid in ids:
                u = self.user_repo.get(uid)
                if u:
                    users.append(u)
            return users
        else:
            return []

    def get_active_alerts_for_user(self, user, now=None):
        now = now or datetime.utcnow()
        alerts = self.alert_repo.list_all()
        out = []
        for a in alerts:
            if not a.is_active(now):
                continue
            if a.visibility_type == VisibilityType.ORG:
                out.append(a)
            elif a.visibility_type == VisibilityType.TEAM:
                if a.visibility_ids and user.team_id in a.visibility_ids:
                    out.append(a)
            elif a.visibility_type == VisibilityType.USER:
                if a.visibility_ids and user.id in a.visibility_ids:
                    out.append(a)
        return out
