# channels/base.py
from abc import ABC, abstractmethod

class ChannelStrategy(ABC):
    @abstractmethod
    def send(self, alert, user, delivery_repo, now=None):
        raise NotImplementedError()
