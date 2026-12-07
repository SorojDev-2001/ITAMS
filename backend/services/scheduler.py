import logging
from datetime import date, timedelta
from apscheduler.schedulers.background import BackgroundScheduler
from models import Asset, MaintenanceSchedule, Role, User
from services.email_service import send_email

logger = logging.getLogger(__name__)
scheduler = BackgroundScheduler()


def _admin_emails():
    admins = (
        User.query.join(Role)
        .filter(Role.name.in_(["admin", "superadmin"]))
        .all()
    )
    return [a.email for a in admins if a.email]


def check_due_maintenance(app):
    """Find preventive maintenance tasks due today or overdue and notify admins."""
    with app.app_context():
        today = date.today()
        due_tasks = MaintenanceSchedule.query.filter(
            MaintenanceSchedule.next_due <= today
        ).all()
        if not due_tasks:
            return

        lines = [
            f"- Asset #{t.asset_id} ({t.asset.serial_no if t.asset else 'N/A'}): "
            f"{t.task} (due {t.next_due.isoformat()})"
            for t in due_tasks
        ]
        body = "The following preventive maintenance tasks are due or overdue:\n\n" + "\n".join(lines)
        emails = _admin_emails()
        send_email(emails, f"[ITAMS] {len(due_tasks)} Preventive Maintenance Task(s) Due", body)
        logger.info("Checked preventive maintenance: %d due/overdue task(s)", len(due_tasks))


def check_warranty_alerts(app):
    """Find assets whose warranty expires within 30 days and notify admins."""
    with app.app_context():
        today = date.today()
        cutoff = today + timedelta(days=30)
        expiring = Asset.query.filter(
            Asset.warranty_expiry.isnot(None),
            Asset.warranty_expiry >= today,
            Asset.warranty_expiry <= cutoff,
        ).all()
        if not expiring:
            return

        lines = [
            f"- Asset #{a.id} ({a.brand or ''} {a.serial_no}): expires {a.warranty_expiry.isoformat()}"
            for a in expiring
        ]
        body = "The following assets have warranties expiring within 30 days:\n\n" + "\n".join(lines)
        emails = _admin_emails()
        send_email(emails, f"[ITAMS] {len(expiring)} Asset Warranty Alert(s)", body)
        logger.info("Checked warranty alerts: %d expiring soon", len(expiring))


def start_scheduler(app):
    """Start APScheduler background jobs if not already running."""
    if scheduler.running:
        return

    scheduler.add_job(
        func=check_due_maintenance,
        args=[app],
        trigger="interval",
        hours=24,
        id="itams_maintenance_check",
        replace_existing=True,
    )
    scheduler.add_job(
        func=check_warranty_alerts,
        args=[app],
        trigger="interval",
        hours=24,
        id="itams_warranty_check",
        replace_existing=True,
    )
    scheduler.start()
