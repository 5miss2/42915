from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from datetime import datetime
from app import db
from app.models import Enrollment, EnrollmentStatus, Course, User, UserRole
from app.utils import admin_required, parent_required, get_current_user

enrollments_bp = Blueprint('enrollments', __name__)

@enrollments_bp.route('', methods=['GET'])
@jwt_required()
def get_enrollments():
    user = get_current_user()
    status = request.args.get('status')
    course_id = request.args.get('course_id')
    parent_id = request.args.get('parent_id')
    
    query = Enrollment.query
    
    if user.role == UserRole.PARENT.value:
        query = query.filter_by(parent_id=user.id)
    elif parent_id and user.role in [UserRole.ADMIN.value, UserRole.TEACHER.value]:
        query = query.filter_by(parent_id=int(parent_id))
    
    if status:
        query = query.filter_by(status=status)
    if course_id:
        query = query.filter_by(course_id=int(course_id))
    
    enrollments = query.all()
    return jsonify([enrollment.to_dict() for enrollment in enrollments]), 200

@enrollments_bp.route('/<int:enrollment_id>', methods=['GET'])
@jwt_required()
def get_enrollment(enrollment_id):
    user = get_current_user()
    enrollment = Enrollment.query.get_or_404(enrollment_id)
    
    if user.role == UserRole.PARENT.value and enrollment.parent_id != user.id:
        return jsonify({'message': '无权查看该报名信息'}), 403
    
    return jsonify(enrollment.to_dict()), 200

@enrollments_bp.route('', methods=['POST'])
@jwt_required()
@parent_required
def create_enrollment():
    user = get_current_user()
    data = request.get_json()
    
    if not data or not data.get('course_id') or not data.get('student_name'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    course = Course.query.get(data['course_id'])
    if not course:
        return jsonify({'message': '课程不存在'}), 404
    
    if course.status != 'active':
        return jsonify({'message': '该课程已停止招生'}), 400
    
    available_slots = course.max_students - course.current_students
    if available_slots <= 0:
        return jsonify({'message': '该课程名额已满'}), 400
    
    existing_enrollment = Enrollment.query.filter_by(
        parent_id=user.id,
        course_id=data['course_id'],
        student_name=data['student_name']
    ).filter(Enrollment.status.in_([EnrollmentStatus.PENDING.value, EnrollmentStatus.ACTIVE.value])).first()
    
    if existing_enrollment:
        return jsonify({'message': '该学生已报名此课程'}), 400
    
    new_enrollment = Enrollment(
        parent_id=user.id,
        course_id=data['course_id'],
        student_name=data['student_name'],
        student_age=data.get('student_age'),
        status=EnrollmentStatus.PENDING.value,
        remaining_hours=0,
        total_paid=0
    )
    
    course.current_students += 1
    
    db.session.add(new_enrollment)
    db.session.commit()
    
    return jsonify({
        'message': '报名成功',
        'enrollment': new_enrollment.to_dict()
    }), 201

@enrollments_bp.route('/<int:enrollment_id>/confirm', methods=['POST'])
@jwt_required()
@admin_required
def confirm_enrollment(enrollment_id):
    enrollment = Enrollment.query.get_or_404(enrollment_id)
    
    if enrollment.status != EnrollmentStatus.PENDING.value:
        return jsonify({'message': '该报名状态不是待确认'}), 400
    
    enrollment.status = EnrollmentStatus.ACTIVE.value
    db.session.commit()
    
    return jsonify({
        'message': '报名确认成功',
        'enrollment': enrollment.to_dict()
    }), 200

@enrollments_bp.route('/<int:enrollment_id>/cancel', methods=['POST'])
@jwt_required()
def cancel_enrollment(enrollment_id):
    user = get_current_user()
    enrollment = Enrollment.query.get_or_404(enrollment_id)
    
    if user.role == UserRole.PARENT.value and enrollment.parent_id != user.id:
        return jsonify({'message': '无权取消该报名'}), 403
    
    if enrollment.status not in [EnrollmentStatus.PENDING.value, EnrollmentStatus.ACTIVE.value]:
        return jsonify({'message': '该报名状态不可取消'}), 400
    
    if enrollment.remaining_hours > 0:
        return jsonify({'message': '该报名还有剩余课时，请先处理退费'}), 400
    
    course = enrollment.course
    if course:
        course.current_students -= 1
    
    enrollment.status = EnrollmentStatus.CANCELLED.value
    db.session.commit()
    
    return jsonify({
        'message': '报名取消成功',
        'enrollment': enrollment.to_dict()
    }), 200

@enrollments_bp.route('/<int:enrollment_id>/complete', methods=['POST'])
@jwt_required()
@admin_required
def complete_enrollment(enrollment_id):
    enrollment = Enrollment.query.get_or_404(enrollment_id)
    
    if enrollment.status != EnrollmentStatus.ACTIVE.value:
        return jsonify({'message': '该报名状态不是进行中'}), 400
    
    enrollment.status = EnrollmentStatus.COMPLETED.value
    enrollment.completed_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({
        'message': '报名已完成',
        'enrollment': enrollment.to_dict()
    }), 200

@enrollments_bp.route('/my-enrollments', methods=['GET'])
@jwt_required()
@parent_required
def get_my_enrollments():
    user = get_current_user()
    status = request.args.get('status')
    
    query = Enrollment.query.filter_by(parent_id=user.id)
    
    if status:
        query = query.filter_by(status=status)
    
    enrollments = query.all()
    return jsonify([enrollment.to_dict() for enrollment in enrollments]), 200

@enrollments_bp.route('/<int:enrollment_id>', methods=['PUT'])
@jwt_required()
@admin_required
def update_enrollment(enrollment_id):
    enrollment = Enrollment.query.get_or_404(enrollment_id)
    data = request.get_json()
    
    if 'student_name' in data:
        enrollment.student_name = data['student_name']
    if 'student_age' in data:
        enrollment.student_age = data['student_age']
    
    db.session.commit()
    
    return jsonify({
        'message': '报名信息更新成功',
        'enrollment': enrollment.to_dict()
    }), 200
