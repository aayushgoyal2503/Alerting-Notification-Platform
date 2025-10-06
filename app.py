# app.py
from datetime import datetime
from flask import Flask, request, jsonify, render_template_string
import os

# create app
app = Flask(__name__)
base_dir = os.path.abspath(os.path.dirname(__file__))
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(base_dir, "app.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# -----------------------
# Mini HTML homepage
# -----------------------
@app.route("/")
def index():
    html = """
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8"/>
      <title>Alerting & Notification Platform</title>
      <style>
        body { font-family: system-ui,Segoe UI,Roboto,Arial; background:#f4f6f8; color:#222; margin:0; }
        header { background:#2563eb; color:white; padding:20px; text-align:center; }
        main { padding:20px; max-width:1000px; margin:20px auto; }
        .card { background:white; padding:16px; border-radius:8px; box-shadow:0 4px 12px rgba(0,0,0,0.06); margin-bottom:12px; }
        a { color:#2563eb; text-decoration:none; font-weight:600; }
        ul { margin:0; padding-left:18px; }
      </style>
    </head>
    <body>
      <header>
        <h1>Alerting & Notification Platform</h1>
        <div>In-App notifications MVP — Flask + SQLAlchemy</div>
      </header>
      <main>
        <div class="card">
          <h3>Pages</h3>
          <ul>
            <li><a href="/admin/alerts-page">Admin: Alerts (HTML)</a></li>
            <li><a href="/admin/create-alert-page">Admin: Create Alert</a></li>
            <li><a href="/analytics/summary-page">Analytics (HTML)</a></li>
            <li><a href="/user/1/alerts-page">User Dashboard (User 1)</a></li>
            <li><a href="/scheduler/trigger-page">Scheduler Trigger (HTML)</a></li>
          </ul>
        </div>

        <div class="card">
          <h3>Raw API endpoints</h3>
          <ul>
            <li><a href="/api/admin/alerts">GET /api/admin/alerts</a></li>
            <li><a href="/api/analytics/summary">GET /api/analytics/summary</a></li>
            <li><a href="/api/user/1/alerts">GET /api/user/1/alerts</a></li>
          </ul>
        </div>

        <div style="text-align:center;color:#666;font-size:0.9rem">Developed by <b>Aayush Goyal</b></div>
      </main>
    </body>
    </html>
    """
    return render_template_string(html)

@app.route("/favicon.ico")
def favicon():
    return "", 204

# -----------------------
# DB & app wiring
# -----------------------
from extensions import db
db.init_app(app)

with app.app_context():
    # import models and services after db init
    from models import Team, User, Alert, NotificationDelivery, UserAlertPreference, Severity, VisibilityType
    from repositories import AlertRepo, UserRepo, TeamRepo, DeliveryRepo, PreferenceRepo
    from channels.inapp import InAppChannel
    from services.alert_service import AlertService
    from services.delivery_service import DeliveryService
    from services.scheduler_service import SchedulerService
    from services.analytics_service import AnalyticsService

    # Repos
    alert_repo = AlertRepo(db.session)
    user_repo = UserRepo(db.session)
    team_repo = TeamRepo(db.session)
    delivery_repo = DeliveryRepo(db.session)
    pref_repo = PreferenceRepo(db.session)

    # Services & channel(s)
    inapp = InAppChannel(db.session, delivery_repo)
    delivery_service = DeliveryService([inapp], delivery_repo)
    alert_service = AlertService(alert_repo, user_repo, team_repo)
    scheduler = SchedulerService(alert_repo, alert_service, delivery_service, pref_repo)
    analytics = AnalyticsService(alert_repo, delivery_repo, pref_repo)

    # create tables if not exists
    db.create_all()

# -----------------------
# Existing API endpoints
# -----------------------
@app.route("/api/admin/alerts", methods=["POST"])
def create_alert():
    data = request.json or {}
    required = ["title", "message", "severity", "visibility_type"]
    for r in required:
        if r not in data:
            return jsonify({"error": f"missing field {r}"}), 400

    a = Alert(
        title=data["title"],
        message=data["message"],
        severity=data["severity"],
        visibility_type=data["visibility_type"],
        visibility_ids=data.get("visibility_ids", None),
        start_at=datetime.fromisoformat(data.get("start_at")) if data.get("start_at") else datetime.utcnow(),
        expires_at=datetime.fromisoformat(data.get("expires_at")) if data.get("expires_at") else None,
        reminder_enabled=data.get("reminder_enabled", True),
        reminder_frequency_minutes=int(data.get("reminder_frequency_minutes", 120)),
    )
    alert_repo.add(a)
    alert_repo.commit()
    return jsonify({"id": a.id}), 201

@app.route("/api/admin/alerts", methods=["GET"])
def list_alerts():
    severity = request.args.get("severity")
    status = request.args.get("status")  # active/expired
    audience = request.args.get("audience")
    alerts = alert_repo.list_all()
    result = []
    now = datetime.utcnow()
    for a in alerts:
        if severity and a.severity != severity:
            continue
        if status:
            if status == "active" and (a.expires_at and a.expires_at < now or a.archived):
                continue
            if status == "expired" and (not a.expires_at or a.expires_at >= now):
                continue
        if audience and audience not in (a.visibility_type or ""):
            continue
        result.append(a.to_dict())
    return jsonify(result)

@app.route("/api/admin/alerts/<int:alert_id>", methods=["PUT"])
def update_alert(alert_id):
    a = alert_repo.get(alert_id)
    if not a:
        return jsonify({"error": "not found"}), 404
    data = request.json or {}
    for field in ("title", "message", "severity", "visibility_type", "visibility_ids", "reminder_enabled", "reminder_frequency_minutes", "start_at", "expires_at", "archived"):
        if field in data:
            val = data[field]
            if field in ("start_at", "expires_at") and val is not None:
                val = datetime.fromisoformat(val)
            setattr(a, field, val)
    alert_repo.commit()
    return jsonify(a.to_dict())

@app.route("/api/admin/alerts/<int:alert_id>/archive", methods=["POST"])
def archive_alert(alert_id):
    a = alert_repo.get(alert_id)
    if not a:
        return jsonify({"error": "not found"}), 404
    a.archived = True
    alert_repo.commit()
    return jsonify({"ok": True})

@app.route("/api/user/<int:user_id>/alerts", methods=["GET"])
def fetch_user_alerts(user_id):
    user = user_repo.get(user_id)
    if not user:
        return jsonify({"error": "user not found"}), 404
    now = datetime.utcnow()
    alerts = alert_service.get_active_alerts_for_user(user, now)
    out = []
    for a in alerts:
        pref = pref_repo.get_or_create(user.id, a.id)
        delivery = delivery_repo.last_delivery_for_user_alert(user.id, a.id)
        out.append({
            "alert": a.to_dict(),
            "preference": pref.to_dict(),
            "last_delivery": delivery.to_dict() if delivery else None
        })
    return jsonify(out)

@app.route("/api/user/<int:user_id>/alerts/<int:alert_id>/snooze", methods=["POST"])
def snooze_alert(user_id, alert_id):
    user = user_repo.get(user_id)
    if not user:
        return jsonify({"error": "user not found"}), 404
    a = alert_repo.get(alert_id)
    if not a:
        return jsonify({"error": "alert not found"}), 404
    pref = pref_repo.get_or_create(user.id, a.id)
    pref.snoozed_until = datetime.utcnow().date()
    pref_repo.commit()
    return jsonify({"ok": True})

@app.route("/api/user/<int:user_id>/alerts/<int:alert_id>/read", methods=["POST"])
def mark_read(user_id, alert_id):
    user = user_repo.get(user_id)
    if not user:
        return jsonify({"error": "user not found"}), 404
    pref = pref_repo.get_or_create(user_id, alert_id)
    pref.read = True
    pref_repo.commit()

    d = delivery_repo.last_delivery_for_user_alert(user_id, alert_id)
    if d:
        from datetime import datetime as _dt
        d.read_at = _dt.utcnow()
        delivery_repo.session.commit()
    return jsonify({"ok": True})

@app.route("/api/user/<int:user_id>/alerts/<int:alert_id>/unread", methods=["POST"])
def mark_unread(user_id, alert_id):
    user = user_repo.get(user_id)
    if not user:
        return jsonify({"error": "user not found"}), 404
    pref = pref_repo.get_or_create(user_id, alert_id)
    pref.read = False
    pref_repo.commit()

    d = delivery_repo.last_delivery_for_user_alert(user_id, alert_id)
    if d:
        d.read_at = None
        delivery_repo.session.commit()
    return jsonify({"ok": True})

@app.route("/api/scheduler/trigger", methods=["POST"])
def trigger_scheduler():
    now = datetime.utcnow()
    results = scheduler.trigger(now)
    return jsonify({"sent": results})

@app.route("/api/admin/alerts/<int:alert_id>/metrics", methods=["GET"])
def admin_alert_metrics(alert_id):
    m = analytics.alert_metrics(alert_id)
    if m is None:
        return jsonify({"error": "alert not found"}), 404
    return jsonify(m)

@app.route("/api/analytics/summary", methods=["GET"])
def analytics_summary():
    return jsonify(analytics.summary())

# -----------------------
# HTML Pages (frontend)
# -----------------------

# Admin: Alerts page (HTML) - lists alerts and links to metrics / edit
@app.route("/admin/alerts-page")
def admin_alerts_page():
    html = """
    <!doctype html><html><head><meta charset="utf-8"><title>Admin: Alerts</title>
    <style>body{font-family:system-ui,Segoe UI,Roboto,Arial;margin:20px;background:#f4f6f8} .card{background:#fff;padding:12px;border-radius:8px;box-shadow:0 6px 18px rgba(0,0,0,.06);margin-bottom:12px} a{color:#2563eb}</style>
    </head><body>
    <h2>Admin — Alerts</h2>
    <div id="container"></div>
    <script>
      async function load(){ 
        const res = await fetch('/api/admin/alerts'); 
        const alerts = await res.json(); 
        const c = document.getElementById('container');
        if(!alerts.length){ c.innerHTML='<div class="card">No alerts</div>'; return; }
        c.innerHTML = alerts.map(a => `
          <div class="card">
            <strong>${a.title}</strong> <small>(${a.severity})</small>
            <div>${a.message}</div>
            <div style="margin-top:8px">
              <a href="/admin/alerts/${a.id}/metrics-page">View metrics</a> |
              <a href="#" onclick="goEdit(${a.id});return false;">Edit (API)</a>
            </div>
          </div>`).join('');
      }

      function goEdit(id){
        const title = prompt('New title (leave empty for no change)');
        if(title===null) return;
        fetch('/api/admin/alerts/'+id, {method:'PUT', headers:{'Content-Type':'application/json'}, body: JSON.stringify({title})})
          .then(r=>r.json()).then(()=>load());
      }

      load();
    </script>
    <p><a href="/">← Back</a></p>
    </body></html>
    """
    return render_template_string(html)

# Admin: Create Alert simple page (HTML)
@app.route("/admin/create-alert-page")
def admin_create_alert_page():
    html = """
    <!doctype html><html><head><meta charset="utf-8"><title>Create Alert</title>
    <style>body{font-family:system-ui,Segoe UI,Roboto,Arial;margin:20px} label{display:block;margin-top:8px}</style>
    </head><body>
    <h2>Create Alert</h2>
    <form id="f">
      <label>Title <input name="title" required></label>
      <label>Message <input name="message" required></label>
      <label>Severity 
        <select name="severity"><option>INFO</option><option>WARNING</option><option>CRITICAL</option></select>
      </label>
      <label>Visibility Type
        <select name="visibility_type"><option value="ORG">ORG</option><option value="TEAM">TEAM</option><option value="USER">USER</option></select>
      </label>
      <label>Visibility IDs (JSON array, e.g. [1,2]) <input name="visibility_ids" placeholder='optional'></label>
      <label>Reminder enabled <input type="checkbox" name="reminder_enabled" checked></label>
      <div style="margin-top:10px"><button>Create</button></div>
    </form>
    <div id="out" style="margin-top:12px"></div>
    <p><a href="/">← Back</a></p>

    <script>
      document.getElementById('f').onsubmit = async e => {
        e.preventDefault();
        const form = new FormData(e.target);
        const payload = {
          title: form.get('title'),
          message: form.get('message'),
          severity: form.get('severity'),
          visibility_type: form.get('visibility_type'),
          reminder_enabled: form.get('reminder_enabled') === 'on' || form.get('reminder_enabled') === 'true'
        };
        const vid = form.get('visibility_ids');
        try { if(vid) payload.visibility_ids = JSON.parse(vid); } catch(err){ alert('visibility_ids must be valid JSON array'); return; }
        const res = await fetch('/api/admin/alerts', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
        const data = await res.json();
        document.getElementById('out').innerText = JSON.stringify(data);
      }
    </script>
    </body></html>
    """
    return render_template_string(html)

# Admin per-alert metrics page (HTML)
@app.route("/admin/alerts/<int:alert_id>/metrics-page")
def admin_alert_metrics_page(alert_id):
    html = """
    <!doctype html><html><head><meta charset="utf-8"><title>Alert Metrics</title>
    <style>body{font-family:system-ui,Segoe UI,Roboto,Arial;margin:20px} .card{background:#fff;padding:12px;border-radius:8px;box-shadow:0 6px 18px rgba(0,0,0,.06);}</style>
    </head><body>
    <h2>Alert Metrics — ID {{id}}</h2>
    <div id="out" class="card">Loading...</div>
    <p><a href="/admin/alerts-page">← Back</a></p>
    <script>
      async function load(){
        const res = await fetch('/api/admin/alerts/{{id}}/metrics');
        const data = await res.json();
        document.getElementById('out').innerHTML = '<pre>'+JSON.stringify(data, null, 2)+'</pre>';
      }
      load();
    </script>
    </body></html>
    """
    return render_template_string(html, id=alert_id)

# Analytics summary page (HTML)
@app.route("/analytics/summary-page")
def analytics_summary_page():
    html = """
    <!doctype html><html><head><meta charset="utf-8"><title>Analytics Summary</title>
    <style>body{font-family:system-ui,Segoe UI,Roboto,Arial;margin:20px} pre{background:#f7fafc;padding:12px;border-radius:8px}</style>
    </head><body>
    <h2>Analytics Summary</h2>
    <div id="out">Loading...</div>
    <p><a href="/">← Back</a></p>
    <script>
      async function load(){
        const res = await fetch('/api/analytics/summary');
        const data = await res.json();
        document.getElementById('out').innerHTML = '<pre>'+JSON.stringify(data, null, 2)+'</pre>';
      }
      load();
    </script>
    </body></html>
    """
    return render_template_string(html)

# User alerts page (HTML) — displays alerts for a user and allows snooze/read/unread
@app.route("/user/<int:user_id>/alerts-page")
def user_alerts_page(user_id):
    html = """
    <!doctype html><html><head><meta charset="utf-8"><title>User Alerts</title>
    <style>body{font-family:system-ui,Segoe UI,Roboto,Arial;margin:20px} .card{background:#fff;padding:12px;border-radius:8px;margin-bottom:12px;box-shadow:0 6px 18px rgba(0,0,0,.06)} button{margin-right:8px}</style>
    </head><body>
    <h2>User Alerts — User {{uid}}</h2>
    <div id="out">Loading...</div>
    <p><a href="/">← Back</a></p>

    <script>
      const uid = {{uid}};

      async function load(){
        const res = await fetch('/api/user/'+uid+'/alerts');
        const data = await res.json();
        if(!data.length){ document.getElementById('out').innerHTML = '<div class="card">No active alerts</div>'; return; }
        document.getElementById('out').innerHTML = data.map(item => {
          const a = item.alert;
          const pref = item.preference || {};
          return `
            <div class="card">
              <strong>${a.title}</strong> <small>(${a.severity})</small>
              <div>${a.message}</div>
              <div style="margin-top:8px">
                <button onclick="snooze(${a.id})">Snooze for today</button>
                <button onclick="markRead(${a.id})">Mark Read</button>
                <button onclick="markUnread(${a.id})">Mark Unread</button>
              </div>
              <div style="margin-top:8px;font-size:.9rem;color:#555">
                Preference: read=${pref.read} snoozed_until=${pref.snoozed_until}
                <div>Last delivery: ${item.last_delivery ? item.last_delivery.delivered_at : 'never'}</div>
              </div>
            </div>`;
        }).join('');
      }

      async function snooze(alertId){
        await fetch('/api/user/'+uid+'/alerts/'+alertId+'/snooze', {method:'POST'});
        load();
      }
      async function markRead(alertId){
        await fetch('/api/user/'+uid+'/alerts/'+alertId+'/read', {method:'POST'});
        load();
      }
      async function markUnread(alertId){
        await fetch('/api/user/'+uid+'/alerts/'+alertId+'/unread', {method:'POST'});
        load();
      }

      load();
    </script>
    </body></html>
    """
    return render_template_string(html, uid=user_id)

# Scheduler trigger page
@app.route("/scheduler/trigger-page")
def scheduler_trigger_page():
    html = """
    <!doctype html><html><head><meta charset="utf-8"><title>Scheduler Trigger</title>
    <style>body{font-family:system-ui,Segoe UI,Roboto,Arial;margin:20px} button{padding:8px 12px}</style>
    </head><body>
    <h2>Manual Scheduler Trigger</h2>
    <p>Click to run the reminder pass (calls POST /api/scheduler/trigger)</p>
    <button id="btn">Run Trigger</button>
    <div id="out" style="margin-top:12px"></div>
    <p><a href="/">← Back</a></p>
    <script>
      document.getElementById('btn').onclick = async () => {
        const res = await fetch('/api/scheduler/trigger', {method:'POST'});
        const data = await res.json();
        document.getElementById('out').innerHTML = '<pre>'+JSON.stringify(data, null, 2)+'</pre>';
      }
    </script>
    </body></html>
    """
    return render_template_string(html)

# -----------------------
# Run server
# -----------------------
if __name__ == "__main__":
    app.run(debug=True)
