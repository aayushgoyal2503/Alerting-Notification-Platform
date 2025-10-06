# services/delivery_service.py
from datetime import datetime

class DeliveryService:
    def __init__(self, channels, delivery_repo):
        self.channels = channels
        self.delivery_repo = delivery_repo

    def send_in_app(self, alert, user, now=None):
        for ch in self.channels:
            try:
                d = ch.send(alert, user, self.delivery_repo, now=now)
            except TypeError:
                d = ch.send(alert, user)
        return True
