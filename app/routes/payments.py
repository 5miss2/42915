from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from datetime import datetime
from app import db
from app.models import Payment, PaymentType, PaymentStatus, Enrollment, EnrollmentStatus, HourRecord, HourRecordType, User, UserRole
from app.utils import admin_required, parent_required, get_current_user

payments_bp = Blueprint('payments', __name__)

@payments_bp.route('', methods=['GET'])
@jwt_required()
def get_payments():
    user = get_current_user()
    payment_type = request.args.get('payment_type')
    status = request.args.get('status')
    parent_id = request.args.get('parent_id')
    enrollment_id = request.args.get('enrollment_id')
    
    query = Payment.query
    
    if user.role == UserRole.PARENT.value:
        query = query.filter_by(parent_id=user.id)
    elif parent_id and user.role in [UserRole.ADMIN.value, UserRole.TEACHER.value]:
        query = query.filter_by(parent_id=int(parent_id))
    
    if payment_type:
        query = query.filter_by(payment_type=payment_type)
    if status:
        query = query.filter_by(status=status)
    if enrollment_id:
        query = query.filter_by(enrollment_id=int(enrollment_id))
    
    payments = query.order_by(Payment.created_at.desc()).all()
    return jsonify([payment.to_dict() for payment in payments]), 200

@payments_bp.route('/<int:payment_id>', methods=['GET'])
@jwt_required()
def get_payment(payment_id):
    user = get_current_user()
    payment = Payment.query.get_or_404(payment_id)
    
    if user.role == UserRole.PARENT.value and payment.parent_id != user.id:
        return jsonify({'message': '无权查看该支付记录'}), 403
    
    return jsonify(payment.to_dict()), 200

@payments_bp.route('/create-payment', methods=['POST'])
@jwt_required()
@admin_required
def create_payment():
    data = request.get_json()
    
    if not data or not data.get('parent_id') or not data.get('amount'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    parent = User.query.filter_by(id=data['parent_id'], role=UserRole.PARENT.value).first()
    if not parent:
        return jsonify({'message': '指定的家长不存在'}), 404
    
    enrollment_id = data.get('enrollment_id')
    enrollment = None
    if enrollment_id:
        enrollment = Enrollment.query.get(enrollment_id)
        if not enrollment:
            return jsonify({'message': '报名记录不存在'}), 404
        if enrollment.parent_id != data['parent_id']:
            return jsonify({'message': '报名记录不属于该家长'}), 400
    
    new_payment = Payment(
        parent_id=data['parent_id'],
        enrollment_id=enrollment_id,
        amount=data['amount'],
        payment_type=PaymentType.PAYMENT.value,
        payment_method=data.get('payment_method'),
        status=PaymentStatus.PENDING.value,
        transaction_id=data.get('transaction_id'),
        notes=data.get('notes')
    )
    
    db.session.add(new_payment)
    db.session.commit()
    
    return jsonify({
        'message': '支付记录创建成功',
        'payment': new_payment.to_dict()
    }), 201

@payments_bp.route('/<int:payment_id>/confirm', methods=['POST'])
@jwt_required()
@admin_required
def confirm_payment(payment_id):
    payment = Payment.query.get_or_404(payment_id)
    
    if payment.status != PaymentStatus.PENDING.value:
        return jsonify({'message': '该支付状态不是待确认'}), 400
    
    payment.status = PaymentStatus.COMPLETED.value
    payment.completed_at = datetime.utcnow()
    
    if payment.payment_type == PaymentType.PAYMENT.value and payment.enrollment_id:
        enrollment = Enrollment.query.get(payment.enrollment_id)
        if enrollment:
            course = enrollment.course
            if course and course.price_per_hour > 0:
                hours_to_add = int(payment.amount / course.price_per_hour)
                if hours_to_add > 0:
                    enrollment.remaining_hours += hours_to_add
                    
                    hour_record = HourRecord(
                        enrollment_id=enrollment.id,
                        hours=hours_to_add,
                        record_type=HourRecordType.ADDITION.value,
                        notes=f'缴费 {payment.amount} 元，增加 {hours_to_add} 课时'
                    )
                    db.session.add(hour_record)
            
            enrollment.total_paid += payment.amount
            
            if enrollment.status == EnrollmentStatus.PENDING.value and enrollment.remaining_hours > 0:
                enrollment.status = EnrollmentStatus.ACTIVE.value
    
    db.session.commit()
    
    return jsonify({
        'message': '支付确认成功',
        'payment': payment.to_dict()
    }), 200

@payments_bp.route('/<int:payment_id>/cancel', methods=['POST'])
@jwt_required()
@admin_required
def cancel_payment(payment_id):
    payment = Payment.query.get_or_404(payment_id)
    
    if payment.status != PaymentStatus.PENDING.value:
        return jsonify({'message': '该支付状态不可取消'}), 400
    
    payment.status = PaymentStatus.CANCELLED.value
    db.session.commit()
    
    return jsonify({
        'message': '支付已取消',
        'payment': payment.to_dict()
    }), 200

@payments_bp.route('/create-refund', methods=['POST'])
@jwt_required()
@admin_required
def create_refund():
    data = request.get_json()
    
    if not data or not data.get('parent_id') or not data.get('enrollment_id') or not data.get('amount'):
        return jsonify({'message': '缺少必要字段'}), 400
    
    parent = User.query.filter_by(id=data['parent_id'], role=UserRole.PARENT.value).first()
    if not parent:
        return jsonify({'message': '指定的家长不存在'}), 404
    
    enrollment = Enrollment.query.get(data['enrollment_id'])
    if not enrollment:
        return jsonify({'message': '报名记录不存在'}), 404
    if enrollment.parent_id != data['parent_id']:
        return jsonify({'message': '报名记录不属于该家长'}), 400
    
    hours_to_refund = data.get('hours', 0)
    if hours_to_refund > 0 and hours_to_refund > enrollment.remaining_hours:
        return jsonify({'message': '退款课时不能超过剩余课时'}), 400
    
    max_refund_amount = 0
    if enrollment.course:
        max_refund_amount = hours_to_refund * enrollment.course.price_per_hour
    
    if data['amount'] > enrollment.total_paid:
        return jsonify({'message': '退款金额不能超过已支付总额'}), 400
    
    new_refund = Payment(
        parent_id=data['parent_id'],
        enrollment_id=data['enrollment_id'],
        amount=data['amount'],
        payment_type=PaymentType.REFUND.value,
        payment_method=data.get('payment_method'),
        status=PaymentStatus.PENDING.value,
        transaction_id=data.get('transaction_id'),
        notes=data.get('notes')
    )
    
    db.session.add(new_refund)
    
    if hours_to_refund > 0:
        enrollment.remaining_hours -= hours_to_refund
        hour_record = HourRecord(
            enrollment_id=enrollment.id,
            hours=hours_to_refund,
            record_type=HourRecordType.ADDITION.value,
            notes=f'退费 {data["amount"]} 元，扣减 {hours_to_refund} 课时'
        )
        db.session.add(hour_record)
    
    db.session.commit()
    
    return jsonify({
        'message': '退款记录创建成功',
        'payment': new_refund.to_dict()
    }), 201

@payments_bp.route('/my-payments', methods=['GET'])
@jwt_required()
@parent_required
def get_my_payments():
    user = get_current_user()
    payment_type = request.args.get('payment_type')
    status = request.args.get('status')
    
    query = Payment.query.filter_by(parent_id=user.id)
    
    if payment_type:
        query = query.filter_by(payment_type=payment_type)
    if status:
        query = query.filter_by(status=status)
    
    payments = query.order_by(Payment.created_at.desc()).all()
    return jsonify([payment.to_dict() for payment in payments]), 200

@payments_bp.route('/<int:enrollment_id>/stats', methods=['GET'])
@jwt_required()
def get_payment_stats(enrollment_id):
    user = get_current_user()
    enrollment = Enrollment.query.get_or_404(enrollment_id)
    
    if user.role == UserRole.PARENT.value and enrollment.parent_id != user.id:
        return jsonify({'message': '无权查看该统计信息'}), 403
    
    total_payments = Payment.query.filter_by(
        enrollment_id=enrollment_id,
        payment_type=PaymentType.PAYMENT.value,
        status=PaymentStatus.COMPLETED.value
    ).all()
    
    total_refunds = Payment.query.filter_by(
        enrollment_id=enrollment_id,
        payment_type=PaymentType.REFUND.value,
        status=PaymentStatus.COMPLETED.value
    ).all()
    
    total_paid = sum(p.amount for p in total_payments)
    total_refunded = sum(p.amount for p in total_refunds)
    
    return jsonify({
        'enrollment_id': enrollment_id,
        'total_paid': total_paid,
        'total_refunded': total_refunded,
        'net_paid': total_paid - total_refunded,
        'remaining_hours': enrollment.remaining_hours,
        'payment_count': len(total_payments),
        'refund_count': len(total_refunds)
    }), 200
