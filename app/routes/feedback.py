from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from datetime import datetime
from app import db
from app.models import Feedback, FeedbackStatus, Enrollment, User, UserRole
from app.utils import parent_required, admin_required, get_current_user

feedback_bp = Blueprint('feedback', __name__)

@feedback_bp.route('', methods=['GET'])
@jwt_required()
def get_feedbacks():
    user = get_current_user()
    status = request.args.get('status')
    course_id = request.args.get('course_id')
    parent_id = request.args.get('parent_id')
    
    query = Feedback.query
    
    if user.role == UserRole.PARENT.value:
        query = query.filter_by(parent_id=user.id)
    elif parent_id and user.role in [UserRole.ADMIN.value, UserRole.TEACHER.value]:
        query = query.filter_by(parent_id=int(parent_id))
    
    if status:
        query = query.filter_by(status=status)
    if course_id:
        query = query.filter_by(course_id=int(course_id))
    
    feedbacks = query.order_by(Feedback.created_at.desc()).all()
    return jsonify([feedback.to_dict() for feedback in feedbacks]), 200

@feedback_bp.route('/<int:feedback_id>', methods=['GET'])
@jwt_required()
def get_feedback(feedback_id):
    user = get_current_user()
    feedback = Feedback.query.get_or_404(feedback_id)
    
    if user.role == UserRole.PARENT.value and feedback.parent_id != user.id:
        return jsonify({'message': '无权查看该反馈'}), 403
    
    return jsonify(feedback.to_dict()), 200

@feedback_bp.route('', methods=['POST'])
@jwt_required()
@parent_required
def create_feedback():
    user = get_current_user()
    data = request.get_json()
    
    if not data or not data.get('title') or not data.get('content'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    course_id = data.get('course_id')
    enrollment_id = data.get('enrollment_id')
    
    if enrollment_id:
        enrollment = Enrollment.query.get(enrollment_id)
        if not enrollment:
            return jsonify({'message': '报名记录不存在'}), 404
        if enrollment.parent_id != user.id:
            return jsonify({'message': '该报名不属于您'}), 403
        if not course_id:
            course_id = enrollment.course_id
    
    new_feedback = Feedback(
        parent_id=user.id,
        course_id=course_id,
        enrollment_id=enrollment_id,
        title=data['title'],
        content=data['content'],
        status=FeedbackStatus.PENDING.value
    )
    
    db.session.add(new_feedback)
    db.session.commit()
    
    return jsonify({
        'message': '反馈提交成功',
        'feedback': new_feedback.to_dict()
    }), 201

@feedback_bp.route('/<int:feedback_id>/reply', methods=['POST'])
@jwt_required()
@admin_required
def reply_feedback(feedback_id):
    user = get_current_user()
    feedback = Feedback.query.get_or_404(feedback_id)
    
    if feedback.status == FeedbackStatus.RESOLVED.value:
        return jsonify({'message': '该反馈已处理，无法重复回复'}), 400
    
    data = request.get_json()
    
    if not data or not data.get('reply'):
        return jsonify({'message': '缺少回复内容'}), 400
    
    feedback.reply = data['reply']
    feedback.replied_by = user.id
    feedback.replied_at = datetime.utcnow()
    feedback.status = FeedbackStatus.RESOLVED.value
    
    db.session.commit()
    
    return jsonify({
        'message': '反馈回复成功',
        'feedback': feedback.to_dict()
    }), 200

@feedback_bp.route('/<int:feedback_id>', methods=['PUT'])
@jwt_required()
def update_feedback(feedback_id):
    user = get_current_user()
    feedback = Feedback.query.get_or_404(feedback_id)
    
    if user.role == UserRole.PARENT.value:
        if feedback.parent_id != user.id:
            return jsonify({'message': '无权修改该反馈'}), 403
        if feedback.status != FeedbackStatus.PENDING.value:
            return jsonify({'message': '该反馈已处理，无法修改'}), 400
    
    data = request.get_json()
    
    if 'title' in data:
        feedback.title = data['title']
    if 'content' in data:
        feedback.content = data['content']
    
    db.session.commit()
    
    return jsonify({
        'message': '反馈更新成功',
        'feedback': feedback.to_dict()
    }), 200

@feedback_bp.route('/<int:feedback_id>', methods=['DELETE'])
@jwt_required()
def delete_feedback(feedback_id):
    user = get_current_user()
    feedback = Feedback.query.get_or_404(feedback_id)
    
    if user.role == UserRole.PARENT.value:
        if feedback.parent_id != user.id:
            return jsonify({'message': '无权删除该反馈'}), 403
        if feedback.status != FeedbackStatus.PENDING.value:
            return jsonify({'message': '该反馈已处理，无法删除'}), 400
    
    db.session.delete(feedback)
    db.session.commit()
    
    return jsonify({'message': '反馈删除成功'}), 200

@feedback_bp.route('/my-feedbacks', methods=['GET'])
@jwt_required()
@parent_required
def get_my_feedbacks():
    user = get_current_user()
    status = request.args.get('status')
    
    query = Feedback.query.filter_by(parent_id=user.id)
    
    if status:
        query = query.filter_by(status=status)
    
    feedbacks = query.order_by(Feedback.created_at.desc()).all()
    return jsonify([feedback.to_dict() for feedback in feedbacks]), 200

@feedback_bp.route('/stats', methods=['GET'])
@jwt_required()
@admin_required
def get_feedback_stats():
    total = Feedback.query.count()
    pending = Feedback.query.filter_by(status=FeedbackStatus.PENDING.value).count()
    resolved = Feedback.query.filter_by(status=FeedbackStatus.RESOLVED.value).count()
    
    recent_feedbacks = Feedback.query.order_by(Feedback.created_at.desc()).limit(10).all()
    
    return jsonify({
        'total': total,
        'pending': pending,
        'resolved': resolved,
        'resolution_rate': round(resolved / total * 100, 2) if total > 0 else 0,
        'recent_feedbacks': [feedback.to_dict() for feedback in recent_feedbacks]
    }), 200

@feedback_bp.route('/<int:feedback_id>/reopen', methods=['POST'])
@jwt_required()
@admin_required
def reopen_feedback(feedback_id):
    feedback = Feedback.query.get_or_404(feedback_id)
    
    if feedback.status != FeedbackStatus.RESOLVED.value:
        return jsonify({'message': '该反馈状态不是已解决'}), 400
    
    feedback.status = FeedbackStatus.PENDING.value
    db.session.commit()
    
    return jsonify({
        'message': '反馈已重新打开',
        'feedback': feedback.to_dict()
    }), 200
