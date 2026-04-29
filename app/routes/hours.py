from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from datetime import datetime, timedelta
from app import db
from app.models import HourRecord, HourRecordType, Enrollment, User, UserRole
from app.utils import admin_required, get_current_user

hours_bp = Blueprint('hours', __name__)

@hours_bp.route('/records', methods=['GET'])
@jwt_required()
def get_hour_records():
    user = get_current_user()
    enrollment_id = request.args.get('enrollment_id')
    record_type = request.args.get('record_type')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    query = HourRecord.query
    
    if user.role == UserRole.PARENT.value:
        enrollments = Enrollment.query.filter_by(parent_id=user.id).all()
        enrollment_ids = [e.id for e in enrollments]
        if enrollment_ids:
            query = query.filter(HourRecord.enrollment_id.in_(enrollment_ids))
        else:
            return jsonify([]), 200
    
    if enrollment_id:
        query = query.filter_by(enrollment_id=int(enrollment_id))
    
    if record_type:
        query = query.filter_by(record_type=record_type)
    
    if start_date:
        try:
            start = datetime.strptime(start_date, '%Y-%m-%d')
            query = query.filter(HourRecord.created_at >= start)
        except ValueError:
            return jsonify({'message': '开始日期格式错误，应为 YYYY-MM-DD'}), 400
    
    if end_date:
        try:
            end = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
            query = query.filter(HourRecord.created_at < end)
        except ValueError:
            return jsonify({'message': '结束日期格式错误，应为 YYYY-MM-DD'}), 400
    
    records = query.order_by(HourRecord.created_at.desc()).all()
    return jsonify([record.to_dict() for record in records]), 200

@hours_bp.route('/records/<int:record_id>', methods=['GET'])
@jwt_required()
def get_hour_record(record_id):
    user = get_current_user()
    record = HourRecord.query.get_or_404(record_id)
    
    if user.role == UserRole.PARENT.value:
        enrollment = Enrollment.query.get(record.enrollment_id)
        if enrollment and enrollment.parent_id != user.id:
            return jsonify({'message': '无权查看该记录'}), 403
    
    return jsonify(record.to_dict()), 200

@hours_bp.route('/add', methods=['POST'])
@jwt_required()
@admin_required
def add_hours():
    data = request.get_json()
    
    if not data or not data.get('enrollment_id') or not data.get('hours'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    enrollment = Enrollment.query.get(data['enrollment_id'])
    if not enrollment:
        return jsonify({'message': '报名记录不存在'}), 404
    
    if data['hours'] <= 0:
        return jsonify({'message': '课时数必须大于0'}), 400
    
    enrollment.remaining_hours += data['hours']
    
    new_record = HourRecord(
        enrollment_id=enrollment.id,
        hours=data['hours'],
        record_type=HourRecordType.ADDITION.value,
        notes=data.get('notes', '手动添加课时')
    )
    
    db.session.add(new_record)
    db.session.commit()
    
    return jsonify({
        'message': '课时添加成功',
        'record': new_record.to_dict(),
        'remaining_hours': enrollment.remaining_hours
    }), 201

@hours_bp.route('/consume', methods=['POST'])
@jwt_required()
@admin_required
def consume_hours():
    data = request.get_json()
    
    if not data or not data.get('enrollment_id') or not data.get('hours'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    enrollment = Enrollment.query.get(data['enrollment_id'])
    if not enrollment:
        return jsonify({'message': '报名记录不存在'}), 404
    
    if data['hours'] <= 0:
        return jsonify({'message': '课时数必须大于0'}), 400
    
    if enrollment.remaining_hours < data['hours']:
        return jsonify({
            'message': '剩余课时不足',
            'remaining_hours': enrollment.remaining_hours
        }), 400
    
    enrollment.remaining_hours -= data['hours']
    
    new_record = HourRecord(
        enrollment_id=enrollment.id,
        hours=data['hours'],
        record_type=HourRecordType.CONSUMPTION.value,
        notes=data.get('notes', '手动扣减课时')
    )
    
    db.session.add(new_record)
    db.session.commit()
    
    return jsonify({
        'message': '课时扣减成功',
        'record': new_record.to_dict(),
        'remaining_hours': enrollment.remaining_hours
    }), 200

@hours_bp.route('/stats/<int:enrollment_id>', methods=['GET'])
@jwt_required()
def get_enrollment_hour_stats(enrollment_id):
    user = get_current_user()
    enrollment = Enrollment.query.get_or_404(enrollment_id)
    
    if user.role == UserRole.PARENT.value and enrollment.parent_id != user.id:
        return jsonify({'message': '无权查看该统计'}), 403
    
    total_added = db.session.query(
        db.func.sum(HourRecord.hours)
    ).filter(
        HourRecord.enrollment_id == enrollment_id,
        HourRecord.record_type == HourRecordType.ADDITION.value
    ).scalar() or 0
    
    total_consumed = db.session.query(
        db.func.sum(HourRecord.hours)
    ).filter(
        HourRecord.enrollment_id == enrollment_id,
        HourRecord.record_type == HourRecordType.CONSUMPTION.value
    ).scalar() or 0
    
    recent_records = HourRecord.query.filter_by(
        enrollment_id=enrollment_id
    ).order_by(HourRecord.created_at.desc()).limit(10).all()
    
    return jsonify({
        'enrollment_id': enrollment_id,
        'student_name': enrollment.student_name,
        'total_added': total_added,
        'total_consumed': total_consumed,
        'remaining_hours': enrollment.remaining_hours,
        'recent_records': [record.to_dict() for record in recent_records]
    }), 200

@hours_bp.route('/my-stats', methods=['GET'])
@jwt_required()
def get_my_hour_stats():
    user = get_current_user()
    
    if user.role != UserRole.PARENT.value:
        return jsonify({'message': '仅家长可查看个人课时统计'}), 403
    
    enrollments = Enrollment.query.filter_by(parent_id=user.id).all()
    
    stats = []
    for enrollment in enrollments:
        total_added = db.session.query(
            db.func.sum(HourRecord.hours)
        ).filter(
            HourRecord.enrollment_id == enrollment.id,
            HourRecord.record_type == HourRecordType.ADDITION.value
        ).scalar() or 0
        
        total_consumed = db.session.query(
            db.func.sum(HourRecord.hours)
        ).filter(
            HourRecord.enrollment_id == enrollment.id,
            HourRecord.record_type == HourRecordType.CONSUMPTION.value
        ).scalar() or 0
        
        stats.append({
            'enrollment_id': enrollment.id,
            'course_id': enrollment.course_id,
            'course_name': enrollment.course.name if enrollment.course else None,
            'student_name': enrollment.student_name,
            'total_added': total_added,
            'total_consumed': total_consumed,
            'remaining_hours': enrollment.remaining_hours,
            'status': enrollment.status
        })
    
    return jsonify({
        'parent_id': user.id,
        'parent_name': user.name,
        'enrollments': stats,
        'total_remaining': sum(s['remaining_hours'] for s in stats)
    }), 200

@hours_bp.route('/monthly-stats', methods=['GET'])
@jwt_required()
@admin_required
def get_monthly_stats():
    year = request.args.get('year', datetime.now().year, type=int)
    month = request.args.get('month', datetime.now().month, type=int)
    
    start_date = datetime(year, month, 1)
    if month == 12:
        end_date = datetime(year + 1, 1, 1)
    else:
        end_date = datetime(year, month + 1, 1)
    
    total_added = db.session.query(
        db.func.sum(HourRecord.hours)
    ).filter(
        HourRecord.record_type == HourRecordType.ADDITION.value,
        HourRecord.created_at >= start_date,
        HourRecord.created_at < end_date
    ).scalar() or 0
    
    total_consumed = db.session.query(
        db.func.sum(HourRecord.hours)
    ).filter(
        HourRecord.record_type == HourRecordType.CONSUMPTION.value,
        HourRecord.created_at >= start_date,
        HourRecord.created_at < end_date
    ).scalar() or 0
    
    records = HourRecord.query.filter(
        HourRecord.created_at >= start_date,
        HourRecord.created_at < end_date
    ).order_by(HourRecord.created_at.desc()).all()
    
    return jsonify({
        'year': year,
        'month': month,
        'total_added': total_added,
        'total_consumed': total_consumed,
        'net_change': total_added - total_consumed,
        'record_count': len(records),
        'records': [record.to_dict() for record in records]
    }), 200
