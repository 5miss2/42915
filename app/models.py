from datetime import datetime
from app import db
from enum import Enum

class UserRole(Enum):
    ADMIN = 'admin'
    TEACHER = 'teacher'
    PARENT = 'parent'

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(120), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    role = db.Column(db.String(20), nullable=False, default=UserRole.PARENT.value)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    enrollments = db.relationship('Enrollment', backref='parent', lazy='dynamic', foreign_keys='Enrollment.parent_id')
    payments = db.relationship('Payment', backref='parent', lazy='dynamic', foreign_keys='Payment.parent_id')
    feedbacks = db.relationship('Feedback', backref='parent', lazy='dynamic', foreign_keys='Feedback.parent_id')
    courses_taught = db.relationship('Course', backref='teacher', lazy='dynamic', foreign_keys='Course.teacher_id')
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'name': self.name,
            'phone': self.phone,
            'email': self.email,
            'role': self.role,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class Course(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    teacher_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    max_students = db.Column(db.Integer, nullable=False, default=30)
    current_students = db.Column(db.Integer, default=0)
    price_per_hour = db.Column(db.Float, nullable=False, default=0.0)
    total_hours = db.Column(db.Integer, nullable=False, default=0)
    schedule = db.Column(db.String(200))
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    status = db.Column(db.String(20), default='active')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    enrollments = db.relationship('Enrollment', backref='course', lazy='dynamic')
    feedbacks = db.relationship('Feedback', backref='course', lazy='dynamic')
    
    def to_dict(self):
        teacher_name = None
        if self.teacher:
            teacher_name = self.teacher.name
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'teacher_id': self.teacher_id,
            'teacher_name': teacher_name,
            'max_students': self.max_students,
            'current_students': self.current_students,
            'price_per_hour': self.price_per_hour,
            'total_hours': self.total_hours,
            'schedule': self.schedule,
            'start_date': self.start_date.isoformat() if self.start_date else None,
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'status': self.status,
            'remaining_slots': self.max_students - self.current_students,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class EnrollmentStatus(Enum):
    PENDING = 'pending'
    ACTIVE = 'active'
    COMPLETED = 'completed'
    CANCELLED = 'cancelled'

class Enrollment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    parent_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'))
    student_name = db.Column(db.String(100), nullable=False)
    student_age = db.Column(db.Integer)
    status = db.Column(db.String(20), default=EnrollmentStatus.PENDING.value)
    remaining_hours = db.Column(db.Integer, default=0)
    total_paid = db.Column(db.Float, default=0.0)
    enrolled_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    
    attendances = db.relationship('Attendance', backref='enrollment', lazy='dynamic')
    hour_records = db.relationship('HourRecord', backref='enrollment', lazy='dynamic')
    
    def to_dict(self):
        course_name = None
        parent_name = None
        if self.course:
            course_name = self.course.name
        if self.parent:
            parent_name = self.parent.name
        return {
            'id': self.id,
            'parent_id': self.parent_id,
            'parent_name': parent_name,
            'course_id': self.course_id,
            'course_name': course_name,
            'student_name': self.student_name,
            'student_age': self.student_age,
            'status': self.status,
            'remaining_hours': self.remaining_hours,
            'total_paid': self.total_paid,
            'enrolled_at': self.enrolled_at.isoformat() if self.enrolled_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None
        }

class PaymentType(Enum):
    PAYMENT = 'payment'
    REFUND = 'refund'

class PaymentStatus(Enum):
    PENDING = 'pending'
    COMPLETED = 'completed'
    CANCELLED = 'cancelled'

class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    parent_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    enrollment_id = db.Column(db.Integer, db.ForeignKey('enrollment.id'))
    amount = db.Column(db.Float, nullable=False)
    payment_type = db.Column(db.String(20), default=PaymentType.PAYMENT.value)
    payment_method = db.Column(db.String(50))
    status = db.Column(db.String(20), default=PaymentStatus.PENDING.value)
    transaction_id = db.Column(db.String(100))
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    
    def to_dict(self):
        parent_name = None
        if self.parent:
            parent_name = self.parent.name
        return {
            'id': self.id,
            'parent_id': self.parent_id,
            'parent_name': parent_name,
            'enrollment_id': self.enrollment_id,
            'amount': self.amount,
            'payment_type': self.payment_type,
            'payment_method': self.payment_method,
            'status': self.status,
            'transaction_id': self.transaction_id,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None
        }

class AttendanceStatus(Enum):
    PRESENT = 'present'
    ABSENT = 'absent'
    LATE = 'late'
    EXCUSED = 'excused'

class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    enrollment_id = db.Column(db.Integer, db.ForeignKey('enrollment.id'))
    date = db.Column(db.Date, nullable=False)
    check_in_time = db.Column(db.Time)
    check_out_time = db.Column(db.Time)
    status = db.Column(db.String(20), default=AttendanceStatus.PRESENT.value)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        student_name = None
        course_name = None
        if self.enrollment:
            student_name = self.enrollment.student_name
            if self.enrollment.course:
                course_name = self.enrollment.course.name
        return {
            'id': self.id,
            'enrollment_id': self.enrollment_id,
            'student_name': student_name,
            'course_name': course_name,
            'date': self.date.isoformat() if self.date else None,
            'check_in_time': str(self.check_in_time) if self.check_in_time else None,
            'check_out_time': str(self.check_out_time) if self.check_out_time else None,
            'status': self.status,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class HourRecordType(Enum):
    CONSUMPTION = 'consumption'
    ADDITION = 'addition'

class HourRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    enrollment_id = db.Column(db.Integer, db.ForeignKey('enrollment.id'))
    hours = db.Column(db.Integer, nullable=False)
    record_type = db.Column(db.String(20), default=HourRecordType.CONSUMPTION.value)
    attendance_id = db.Column(db.Integer, db.ForeignKey('attendance.id'))
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        student_name = None
        course_name = None
        if self.enrollment:
            student_name = self.enrollment.student_name
            if self.enrollment.course:
                course_name = self.enrollment.course.name
        return {
            'id': self.id,
            'enrollment_id': self.enrollment_id,
            'student_name': student_name,
            'course_name': course_name,
            'hours': self.hours,
            'record_type': self.record_type,
            'attendance_id': self.attendance_id,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class FeedbackStatus(Enum):
    PENDING = 'pending'
    RESOLVED = 'resolved'

class Feedback(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    parent_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'))
    enrollment_id = db.Column(db.Integer, db.ForeignKey('enrollment.id'))
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default=FeedbackStatus.PENDING.value)
    reply = db.Column(db.Text)
    replied_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    replied_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        parent_name = None
        course_name = None
        replier_name = None
        if self.parent:
            parent_name = self.parent.name
        if self.course:
            course_name = self.course.name
        if self.replied_by:
            replier = User.query.get(self.replied_by)
            if replier:
                replier_name = replier.name
        return {
            'id': self.id,
            'parent_id': self.parent_id,
            'parent_name': parent_name,
            'course_id': self.course_id,
            'course_name': course_name,
            'enrollment_id': self.enrollment_id,
            'title': self.title,
            'content': self.content,
            'status': self.status,
            'reply': self.reply,
            'replied_by': self.replied_by,
            'replier_name': replier_name,
            'replied_at': self.replied_at.isoformat() if self.replied_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }
