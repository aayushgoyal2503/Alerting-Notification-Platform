# channels/inapp.py
from .base import ChannelStrategy
from datetime import datetime

class InAppChannel(ChannelStrategy):
    def __init__(self, session, delivery_repo):
        self.session = session
        self.delivery_repo = delivery_repo

    def send(self, alert, user, delivery_repo=None, now=None):
        # delivery_repo param is optional; prefer instance in self.delivery_repo
        repo = delivery_repo or self.delivery_repo
        now = now or datetime.utcnow()
        d = repo.create(alert.id, user.id, channel="IN_APP")
        return d
