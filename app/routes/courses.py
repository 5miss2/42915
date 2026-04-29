from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from datetime import datetime
from app import db
from app.models import Course, User, UserRole
from app.utils import admin_required, teacher_required, get_current_user

courses_bp = Blueprint('courses', __name__)

@courses_bp.route('', methods=['GET'])
@jwt_required()
def get_courses():
    status = request.args.get('status')
    teacher_id = request.args.get('teacher_id')
    
    query = Course.query
    
    if status:
        query = query.filter_by(status=status)
    if teacher_id:
        query = query.filter_by(teacher_id=int(teacher_id))
    
    courses = query.all()
    return jsonify([course.to_dict() for course in courses]), 200

@courses_bp.route('/<int:course_id>', methods=['GET'])
@jwt_required()
def get_course(course_id):
    course = Course.query.get_or_404(course_id)
    return jsonify(course.to_dict()), 200

@courses_bp.route('', methods=['POST'])
@jwt_required()
@admin_required
def create_course():
    data = request.get_json()
    
    if not data or not data.get('name') or not data.get('price_per_hour') or not data.get('total_hours'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    teacher_id = data.get('teacher_id')
    if teacher_id:
        teacher = User.query.filter_by(id=teacher_id, role=UserRole.TEACHER.value).first()
        if not teacher:
            return jsonify({'message': '指定的老师不存在'}), 400
    
    start_date = None
    if data.get('start_date'):
        try:
            start_date = datetime.strptime(data['start_date'], '%Y-%m-%d').date()
        except ValueError:
            return jsonify({'message': '开始日期格式错误，应为 YYYY-MM-DD'}), 400
    
    end_date = None
    if data.get('end_date'):
        try:
            end_date = datetime.strptime(data['end_date'], '%Y-%m-%d').date()
        except ValueError:
            return jsonify({'message': '结束日期格式错误，应为 YYYY-MM-DD'}), 400
    
    new_course = Course(
        name=data['name'],
        description=data.get('description'),
        teacher_id=teacher_id,
        max_students=data.get('max_students', 30),
        current_students=0,
        price_per_hour=data['price_per_hour'],
        total_hours=data['total_hours'],
        schedule=data.get('schedule'),
        start_date=start_date,
        end_date=end_date,
        status=data.get('status', 'active')
    )
    
    db.session.add(new_course)
    db.session.commit()
    
    return jsonify({
        'message': '课程创建成功',
        'course': new_course.to_dict()
    }), 201

@courses_bp.route('/<int:course_id>', methods=['PUT'])
@jwt_required()
@admin_required
def update_course(course_id):
    course = Course.query.get_or_404(course_id)
    data = request.get_json()
    
    if 'name' in data:
        course.name = data['name']
    if 'description' in data:
        course.description = data['description']
    if 'teacher_id' in data:
        if data['teacher_id']:
            teacher = User.query.filter_by(id=data['teacher_id'], role=UserRole.TEACHER.value).first()
            if not teacher:
                return jsonify({'message': '指定的老师不存在'}), 400
        course.teacher_id = data['teacher_id']
    if 'max_students' in data:
        if data['max_students'] < course.current_students:
            return jsonify({'message': '最大名额不能小于当前报名人数'}), 400
        course.max_students = data['max_students']
    if 'price_per_hour' in data:
        course.price_per_hour = data['price_per_hour']
    if 'total_hours' in data:
        course.total_hours = data['total_hours']
    if 'schedule' in data:
        course.schedule = data['schedule']
    if 'start_date' in data:
        try:
            course.start_date = datetime.strptime(data['start_date'], '%Y-%m-%d').date()
        except ValueError:
            return jsonify({'message': '开始日期格式错误，应为 YYYY-MM-DD'}), 400
    if 'end_date' in data:
        try:
            course.end_date = datetime.strptime(data['end_date'], '%Y-%m-%d').date()
        except ValueError:
            return jsonify({'message': '结束日期格式错误，应为 YYYY-MM-DD'}), 400
    if 'status' in data:
        course.status = data['status']
    
    db.session.commit()
    
    return jsonify({
        'message': '课程更新成功',
        'course': course.to_dict()
    }), 200

@courses_bp.route('/<int:course_id>', methods=['DELETE'])
@jwt_required()
@admin_required
def delete_course(course_id):
    course = Course.query.get_or_404(course_id)
    
    if course.current_students > 0:
        return jsonify({'message': '该课程已有学生报名，无法删除'}), 400
    
    db.session.delete(course)
    db.session.commit()
    
    return jsonify({'message': '课程删除成功'}), 200

@courses_bp.route('/<int:course_id>/check-availability', methods=['GET'])
@jwt_required()
def check_availability(course_id):
    course = Course.query.get_or_404(course_id)
    
    available_slots = course.max_students - course.current_students
    
    return jsonify({
        'course_id': course.id,
        'course_name': course.name,
        'max_students': course.max_students,
        'current_students': course.current_students,
        'available_slots': available_slots,
        'is_available': available_slots > 0 and course.status == 'active'
    }), 200

@courses_bp.route('/my-courses', methods=['GET'])
@jwt_required()
@teacher_required
def get_my_courses():
    user = get_current_user()
    
    courses = Course.query.filter_by(teacher_id=user.id).all()
    
    return jsonify([course.to_dict() for course in courses]), 200
