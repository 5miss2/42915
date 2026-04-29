from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from datetime import datetime, date, time
from app import db
from app.models import Attendance, AttendanceStatus, Enrollment, EnrollmentStatus, HourRecord, HourRecordType, Course, User, UserRole
from app.utils import teacher_required, get_current_user

attendance_bp = Blueprint('attendance', __name__)

@attendance_bp.route('', methods=['GET'])
@jwt_required()
def get_attendances():
    user = get_current_user()
    enrollment_id = request.args.get('enrollment_id')
    course_id = request.args.get('course_id')
    date_str = request.args.get('date')
    status = request.args.get('status')
    
    query = Attendance.query
    
    if enrollment_id:
        query = query.filter_by(enrollment_id=int(enrollment_id))
    
    if course_id:
        course = Course.query.get(course_id)
        if course:
            enrollment_ids = [e.id for e in course.enrollments]
            query = query.filter(Attendance.enrollment_id.in_(enrollment_ids))
    
    if date_str:
        try:
            query_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            query = query.filter_by(date=query_date)
        except ValueError:
            return jsonify({'message': '日期格式错误，应为 YYYY-MM-DD'}), 400
    
    if status:
        query = query.filter_by(status=status)
    
    attendances = query.order_by(Attendance.date.desc(), Attendance.created_at.desc()).all()
    return jsonify([attendance.to_dict() for attendance in attendances]), 200

@attendance_bp.route('/<int:attendance_id>', methods=['GET'])
@jwt_required()
def get_attendance(attendance_id):
    attendance = Attendance.query.get_or_404(attendance_id)
    return jsonify(attendance.to_dict()), 200

@attendance_bp.route('/check-in', methods=['POST'])
@jwt_required()
@teacher_required
def check_in():
    data = request.get_json()
    
    if not data or not data.get('enrollment_id'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    enrollment = Enrollment.query.get(data['enrollment_id'])
    if not enrollment:
        return jsonify({'message': '报名记录不存在'}), 404
    
    if enrollment.status != EnrollmentStatus.ACTIVE.value:
        return jsonify({'message': '该报名状态不是进行中'}), 400
    
    today = date.today()
    
    existing_attendance = Attendance.query.filter_by(
        enrollment_id=enrollment.id,
        date=today
    ).first()
    
    if existing_attendance:
        return jsonify({
            'message': '今日已签到',
            'attendance': existing_attendance.to_dict()
        }), 400
    
    check_in_time_str = data.get('check_in_time')
    check_in_time = None
    if check_in_time_str:
        try:
            check_in_time = datetime.strptime(check_in_time_str, '%H:%M').time()
        except ValueError:
            return jsonify({'message': '时间格式错误，应为 HH:MM'}), 400
    else:
        check_in_time = datetime.now().time()
    
    new_attendance = Attendance(
        enrollment_id=enrollment.id,
        date=today,
        check_in_time=check_in_time,
        status=AttendanceStatus.PRESENT.value,
        notes=data.get('notes')
    )
    
    db.session.add(new_attendance)
    db.session.commit()
    
    return jsonify({
        'message': '签到成功',
        'attendance': new_attendance.to_dict()
    }), 201

@attendance_bp.route('/<int:attendance_id>/check-out', methods=['POST'])
@jwt_required()
@teacher_required
def check_out(attendance_id):
    attendance = Attendance.query.get_or_404(attendance_id)
    
    if attendance.check_out_time:
        return jsonify({'message': '已签退，无需重复操作'}), 400
    
    data = request.get_json() or {}
    
    check_out_time_str = data.get('check_out_time')
    check_out_time = None
    if check_out_time_str:
        try:
            check_out_time = datetime.strptime(check_out_time_str, '%H:%M').time()
        except ValueError:
            return jsonify({'message': '时间格式错误，应为 HH:MM'}), 400
    else:
        check_out_time = datetime.now().time()
    
    attendance.check_out_time = check_out_time
    
    hours_to_consume = data.get('hours', 1)
    enrollment = attendance.enrollment
    
    if enrollment and enrollment.remaining_hours > 0:
        if hours_to_consume > enrollment.remaining_hours:
            hours_to_consume = enrollment.remaining_hours
        
        enrollment.remaining_hours -= hours_to_consume
        
        hour_record = HourRecord(
            enrollment_id=enrollment.id,
            hours=hours_to_consume,
            record_type=HourRecordType.CONSUMPTION.value,
            attendance_id=attendance.id,
            notes=f'{attendance.date} 上课，消耗 {hours_to_consume} 课时'
        )
        db.session.add(hour_record)
    
    db.session.commit()
    
    return jsonify({
        'message': '签退成功',
        'attendance': attendance.to_dict()
    }), 200

@attendance_bp.route('/<int:attendance_id>', methods=['PUT'])
@jwt_required()
@teacher_required
def update_attendance(attendance_id):
    attendance = Attendance.query.get_or_404(attendance_id)
    data = request.get_json()
    
    if 'status' in data:
        if data['status'] not in [s.value for s in AttendanceStatus]:
            return jsonify({'message': '无效的考勤状态'}), 400
        attendance.status = data['status']
    if 'notes' in data:
        attendance.notes = data['notes']
    
    db.session.commit()
    
    return jsonify({
        'message': '考勤记录更新成功',
        'attendance': attendance.to_dict()
    }), 200

@attendance_bp.route('/batch-check-in', methods=['POST'])
@jwt_required()
@teacher_required
def batch_check_in():
    data = request.get_json()
    
    if not data or not data.get('enrollment_ids'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    today = date.today()
    check_in_time = datetime.now().time()
    results = []
    
    for enrollment_id in data['enrollment_ids']:
        enrollment = Enrollment.query.get(enrollment_id)
        if not enrollment:
            results.append({'enrollment_id': enrollment_id, 'status': 'error', 'message': '报名记录不存在'})
            continue
        
        if enrollment.status != EnrollmentStatus.ACTIVE.value:
            results.append({'enrollment_id': enrollment_id, 'status': 'error', 'message': '报名状态不是进行中'})
            continue
        
        existing_attendance = Attendance.query.filter_by(
            enrollment_id=enrollment.id,
            date=today
        ).first()
        
        if existing_attendance:
            results.append({'enrollment_id': enrollment_id, 'status': 'error', 'message': '今日已签到'})
            continue
        
        new_attendance = Attendance(
            enrollment_id=enrollment.id,
            date=today,
            check_in_time=check_in_time,
            status=AttendanceStatus.PRESENT.value
        )
        
        db.session.add(new_attendance)
        results.append({'enrollment_id': enrollment_id, 'status': 'success', 'message': '签到成功'})
    
    db.session.commit()
    
    return jsonify({
        'message': '批量签到完成',
        'results': results
    }), 200

@attendance_bp.route('/my-attendances', methods=['GET'])
@jwt_required()
def get_my_attendances():
    user = get_current_user()
    
    if user.role == UserRole.TEACHER.value:
        courses = Course.query.filter_by(teacher_id=user.id).all()
        enrollment_ids = []
        for course in courses:
            enrollment_ids.extend([e.id for e in course.enrollments])
        
        if enrollment_ids:
            attendances = Attendance.query.filter(
                Attendance.enrollment_id.in_(enrollment_ids)
            ).order_by(Attendance.date.desc(), Attendance.created_at.desc()).all()
        else:
            attendances = []
    
    elif user.role == UserRole.PARENT.value:
        enrollments = Enrollment.query.filter_by(parent_id=user.id).all()
        enrollment_ids = [e.id for e in enrollments]
        
        if enrollment_ids:
            attendances = Attendance.query.filter(
                Attendance.enrollment_id.in_(enrollment_ids)
            ).order_by(Attendance.date.desc(), Attendance.created_at.desc()).all()
        else:
            attendances = []
    
    else:
        attendances = Attendance.query.order_by(Attendance.date.desc(), Attendance.created_at.desc()).all()
    
    return jsonify([attendance.to_dict() for attendance in attendances]), 200

@attendance_bp.route('/stats/<int:enrollment_id>', methods=['GET'])
@jwt_required()
def get_attendance_stats(enrollment_id):
    enrollment = Enrollment.query.get_or_404(enrollment_id)
    
    total_attendances = Attendance.query.filter_by(enrollment_id=enrollment_id).count()
    present_count = Attendance.query.filter_by(
        enrollment_id=enrollment_id,
        status=AttendanceStatus.PRESENT.value
    ).count()
    absent_count = Attendance.query.filter_by(
        enrollment_id=enrollment_id,
        status=AttendanceStatus.ABSENT.value
    ).count()
    late_count = Attendance.query.filter_by(
        enrollment_id=enrollment_id,
        status=AttendanceStatus.LATE.value
    ).count()
    excused_count = Attendance.query.filter_by(
        enrollment_id=enrollment_id,
        status=AttendanceStatus.EXCUSED.value
    ).count()
    
    return jsonify({
        'enrollment_id': enrollment_id,
        'student_name': enrollment.student_name,
        'total_attendances': total_attendances,
        'present': present_count,
        'absent': absent_count,
        'late': late_count,
        'excused': excused_count,
        'attendance_rate': round(present_count / total_attendances * 100, 2) if total_attendances > 0 else 0
    }), 200
