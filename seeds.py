# seeds.py
from datetime import datetime, timedelta
from app import app
from extensions import db
from models import Team, User, Alert, Severity, VisibilityType

with app.app_context():
    db.create_all()

    # Clean existing
    Team.query.delete()
    User.query.delete()
    Alert.query.delete()
    db.session.commit()

    # Teams
    eng = Team(name="Engineering")
    mkt = Team(name="Marketing")
    db.session.add_all([eng, mkt])
    db.session.commit()

    # Users
    alice = User(name="Alice", team_id=eng.id)
    bob = User(name="Bob", team_id=eng.id)
    carol = User(name="Carol", team_id=mkt.id)
    dave = User(name="Dave", team_id=None)
    db.session.add_all([alice, bob, carol, dave])
    db.session.commit()

    now = datetime.utcnow()
    alerts = [
        Alert(
            title="Org wide critical downtime",
            message="We have a scheduled downtime",
            severity=Severity.CRITICAL,
            visibility_type=VisibilityType.ORG,
            start_at=now - timedelta(hours=1),
            expires_at=now + timedelta(days=7),
            reminder_enabled=True
        ),
        Alert(
            title="Engineering deploy note",
            message="Please check your deployments",
            severity=Severity.WARNING,
            visibility_type=VisibilityType.TEAM,
            visibility_ids=[eng.id],
            start_at=now - timedelta(hours=1),
            expires_at=now + timedelta(days=3),
            reminder_enabled=True
        ),
        Alert(
            title="Private note for Carol",
            message="Hi Carol: you have a one-off note",
            severity=Severity.INFO,
            visibility_type=VisibilityType.USER,
            visibility_ids=[carol.id],
            start_at=now - timedelta(hours=1),
            expires_at=now + timedelta(days=1),
            reminder_enabled=False
        )
    ]
    db.session.add_all(alerts)
    db.session.commit()
    print("Seeded teams, users, alerts")
