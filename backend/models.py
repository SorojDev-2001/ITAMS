from datetime import date, datetime, timezone
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import inspect as sa_inspect

db = SQLAlchemy()


# ---------------------------------------------------------------------------
# Lookup Tables (5)
# ---------------------------------------------------------------------------

class Role(db.Model):
    __tablename__ = "itams_roles"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(30), unique=True, nullable=False)

    users = db.relationship("User", back_populates="role", lazy=True)

    def to_dict(self):
        return {"id": self.id, "name": self.name}


class AssetType(db.Model):
    __tablename__ = "itams_asset_types"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)

    assets = db.relationship("Asset", back_populates="asset_type", lazy=True)

    def to_dict(self):
        return {"id": self.id, "name": self.name}


class AssetCondition(db.Model):
    __tablename__ = "itams_asset_conditions"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(30), unique=True, nullable=False)

    assets = db.relationship("Asset", back_populates="condition", lazy=True)

    def to_dict(self):
        return {"id": self.id, "name": self.name}


class Priority(db.Model):
    __tablename__ = "itams_priorities"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(20), unique=True, nullable=False)

    issues = db.relationship("Issue", back_populates="priority", lazy=True)

    def to_dict(self):
        return {"id": self.id, "name": self.name}


class WorkOrderStatus(db.Model):
    __tablename__ = "itams_work_order_statuses"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(30), unique=True, nullable=False)

    work_orders = db.relationship("WorkOrder", back_populates="status", lazy=True)

    def to_dict(self):
        return {"id": self.id, "name": self.name}


# ---------------------------------------------------------------------------
# Main Tables (5 + 1 = 6: users, assets, issues, work_orders, schedules, parts)
# ---------------------------------------------------------------------------

class User(db.Model):
    __tablename__ = "itams_users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role_id = db.Column(db.Integer, db.ForeignKey("itams_roles.id"), nullable=False)

    role = db.relationship("Role", back_populates="users")
    reported_issues = db.relationship(
        "Issue", back_populates="reporter", foreign_keys="Issue.reported_by", lazy=True
    )
    assigned_work_orders = db.relationship(
        "WorkOrder", back_populates="technician", foreign_keys="WorkOrder.technician_id", lazy=True
    )
    asset_assignments = db.relationship("AssetAssignment", back_populates="user", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "role_id": self.role_id,
            "role": self.role.name if self.role else None,
        }


class Asset(db.Model):
    __tablename__ = "itams_assets"

    id = db.Column(db.Integer, primary_key=True)
    type_id = db.Column(db.Integer, db.ForeignKey("itams_asset_types.id"), nullable=False)
    brand = db.Column(db.String(100))
    serial_no = db.Column(db.String(100), unique=True, nullable=False)
    purchase_date = db.Column(db.Date)
    purchase_price = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    warranty_expiry = db.Column(db.Date)
    location = db.Column(db.String(100))
    condition_id = db.Column(
        db.Integer, db.ForeignKey("itams_asset_conditions.id"), nullable=False
    )

    asset_type = db.relationship("AssetType", back_populates="assets")
    condition = db.relationship("AssetCondition", back_populates="assets")
    issues = db.relationship(
        "Issue", back_populates="asset", cascade="all, delete-orphan", lazy=True
    )
    maintenance_schedules = db.relationship(
        "MaintenanceSchedule", back_populates="asset", cascade="all, delete-orphan", lazy=True
    )
    assignments = db.relationship(
        "AssetAssignment", back_populates="asset", cascade="all, delete-orphan", lazy=True
    )

    @property
    def current_assignment(self):
        if "assignments" not in sa_inspect(self).unloaded:
            active = [a for a in self.assignments if a.returned_date is None]
            return max(active, key=lambda a: a.id) if active else None
        return (
            AssetAssignment.query.filter_by(asset_id=self.id, returned_date=None)
            .order_by(AssetAssignment.id.desc())
            .first()
        )

    def to_dict(self):
        active = self.current_assignment
        return {
            "id": self.id,
            "type_id": self.type_id,
            "type": self.asset_type.name if self.asset_type else None,
            "brand": self.brand,
            "serial_no": self.serial_no,
            "purchase_date": self.purchase_date.isoformat() if self.purchase_date else None,
            "purchase_price": float(self.purchase_price or 0),
            "warranty_expiry": self.warranty_expiry.isoformat() if self.warranty_expiry else None,
            "location": self.location,
            "condition_id": self.condition_id,
            "condition": self.condition.name if self.condition else None,
            "current_holder": (
                {"id": active.user.id, "name": active.user.name, "email": active.user.email}
                if active and active.user
                else None
            ),
        }


class Issue(db.Model):
    __tablename__ = "itams_issues"

    id = db.Column(db.Integer, primary_key=True)
    tracking_id = db.Column(db.String(30), unique=True, nullable=False)
    asset_id = db.Column(
        db.Integer, db.ForeignKey("itams_assets.id", ondelete="CASCADE"), nullable=False
    )
    reported_by = db.Column(db.Integer, db.ForeignKey("itams_users.id"), nullable=False)
    description = db.Column(db.Text, nullable=False)
    priority_id = db.Column(db.Integer, db.ForeignKey("itams_priorities.id"), nullable=False)

    asset = db.relationship("Asset", back_populates="issues")
    reporter = db.relationship("User", back_populates="reported_issues", foreign_keys=[reported_by])
    priority = db.relationship("Priority", back_populates="issues")
    work_order = db.relationship(
        "WorkOrder", back_populates="issue", uselist=False, cascade="all, delete-orphan"
    )


class WorkOrder(db.Model):
    __tablename__ = "itams_work_orders"

    id = db.Column(db.Integer, primary_key=True)
    issue_id = db.Column(
        db.Integer,
        db.ForeignKey("itams_issues.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    technician_id = db.Column(db.Integer, db.ForeignKey("itams_users.id"), nullable=True)
    status_id = db.Column(
        db.Integer, db.ForeignKey("itams_work_order_statuses.id"), nullable=False
    )
    repair_notes = db.Column(db.Text)
    labor_cost = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    resolved_at = db.Column(db.DateTime(timezone=True), nullable=True)

    issue = db.relationship("Issue", back_populates="work_order")
    technician = db.relationship(
        "User", back_populates="assigned_work_orders", foreign_keys=[technician_id]
    )
    status = db.relationship("WorkOrderStatus", back_populates="work_orders")
    parts_used = db.relationship(
        "WorkOrderPart", back_populates="work_order", cascade="all, delete-orphan", lazy=True
    )

    @property
    def parts_cost(self):
        return sum(float(p.unit_cost or 0) * p.quantity for p in self.parts_used)

    @property
    def total_cost(self):
        return float(self.labor_cost or 0) + self.parts_cost

    def to_dict(self):
        issue = self.issue
        asset = issue.asset if issue else None
        return {
            "id": self.id,
            "issue_id": self.issue_id,
            "tracking_id": issue.tracking_id if issue else None,
            "description": issue.description if issue else None,
            "priority_id": issue.priority_id if issue else None,
            "priority": issue.priority.name if issue and issue.priority else None,
            "asset_id": asset.id if asset else None,
            "asset": (
                {
                    "id": asset.id,
                    "serial_no": asset.serial_no,
                    "brand": asset.brand,
                    "type": asset.asset_type.name if asset.asset_type else None,
                }
                if asset
                else None
            ),
            "reported_by": issue.reported_by if issue else None,
            "reporter_name": issue.reporter.name if issue and issue.reporter else None,
            "technician_id": self.technician_id,
            "technician_name": self.technician.name if self.technician else None,
            "status_id": self.status_id,
            "status": self.status.name if self.status else None,
            "repair_notes": self.repair_notes,
            "labor_cost": float(self.labor_cost or 0),
            "parts_cost": round(self.parts_cost, 2),
            "total_cost": round(self.total_cost, 2),
            "parts": [p.to_dict() for p in self.parts_used],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
        }


class MaintenanceSchedule(db.Model):
    __tablename__ = "itams_maintenance_schedules"

    id = db.Column(db.Integer, primary_key=True)
    asset_id = db.Column(
        db.Integer, db.ForeignKey("itams_assets.id", ondelete="CASCADE"), nullable=False
    )
    task = db.Column(db.String(200), nullable=False)
    interval_days = db.Column(db.Integer, nullable=False)
    next_due = db.Column(db.Date, nullable=False)

    asset = db.relationship("Asset", back_populates="maintenance_schedules")

    def to_dict(self):
        return {
            "id": self.id,
            "asset_id": self.asset_id,
            "asset": (
                {
                    "id": self.asset.id,
                    "serial_no": self.asset.serial_no,
                    "brand": self.asset.brand,
                    "type": self.asset.asset_type.name if self.asset.asset_type else None,
                }
                if self.asset
                else None
            ),
            "task": self.task,
            "interval_days": self.interval_days,
            "next_due": self.next_due.isoformat() if self.next_due else None,
        }


class Part(db.Model):
    __tablename__ = "itams_parts"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    unit_price = db.Column(db.Numeric(12, 2), nullable=False, default=0)

    work_order_parts = db.relationship("WorkOrderPart", back_populates="part", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "unit_price": float(self.unit_price or 0),
        }


# ---------------------------------------------------------------------------
# Junction Tables (2)
# ---------------------------------------------------------------------------

class WorkOrderPart(db.Model):
    __tablename__ = "itams_work_order_parts"

    work_order_id = db.Column(
        db.Integer,
        db.ForeignKey("itams_work_orders.id", ondelete="CASCADE"),
        primary_key=True,
    )
    part_id = db.Column(
        db.Integer,
        db.ForeignKey("itams_parts.id"),
        primary_key=True,
    )
    quantity = db.Column(db.Integer, nullable=False, default=1)
    unit_cost = db.Column(db.Numeric(12, 2), nullable=False)

    work_order = db.relationship("WorkOrder", back_populates="parts_used")
    part = db.relationship("Part", back_populates="work_order_parts")

    def to_dict(self):
        return {
            "work_order_id": self.work_order_id,
            "part_id": self.part_id,
            "part_name": self.part.name if self.part else None,
            "quantity": self.quantity,
            "unit_cost": float(self.unit_cost or 0),
            "subtotal": round(float(self.unit_cost or 0) * self.quantity, 2),
        }


class AssetAssignment(db.Model):
    __tablename__ = "itams_asset_assignments"

    id = db.Column(db.Integer, primary_key=True)
    asset_id = db.Column(
        db.Integer, db.ForeignKey("itams_assets.id", ondelete="CASCADE"), nullable=False
    )
    user_id = db.Column(db.Integer, db.ForeignKey("itams_users.id"), nullable=False)
    assigned_date = db.Column(db.Date, nullable=False, default=date.today)
    returned_date = db.Column(db.Date, nullable=True)

    asset = db.relationship("Asset", back_populates="assignments")
    user = db.relationship("User", back_populates="asset_assignments")

    def to_dict(self):
        return {
            "id": self.id,
            "asset_id": self.asset_id,
            "user_id": self.user_id,
            "user_name": self.user.name if self.user else None,
            "user_email": self.user.email if self.user else None,
            "assigned_date": self.assigned_date.isoformat() if self.assigned_date else None,
            "returned_date": self.returned_date.isoformat() if self.returned_date else None,
        }
