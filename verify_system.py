#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
课外班报名系统 - 完整功能验证脚本
"""

import sys
import json

try:
    import requests
except ImportError:
    print('安装 requests 库...')
    import subprocess
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'requests'])
    import requests

BASE_URL = 'http://127.0.0.1:5001/api'

class TestResult:
    def __init__(self):
        self.passed = []
        self.failed = []
    
    def add_pass(self, name):
        self.passed.append(name)
        print(f'  ✓ {name}')
    
    def add_fail(self, name, error):
        self.failed.append((name, error))
        print(f'  ✗ {name}: {error}')
    
    def summary(self):
        print('\n' + '='*60)
        print('测试结果汇总')
        print('='*60)
        print(f'通过: {len(self.passed)} 项')
        print(f'失败: {len(self.failed)} 项')
        
        if self.failed:
            print('\n失败详情:')
            for name, error in self.failed:
                print(f'  - {name}: {error}')
        
        return len(self.failed) == 0

result = TestResult()
session = requests.Session()

# 存储测试过程中创建的资源ID
admin_token = None
teacher_token = None
parent_token = None
admin_id = None
teacher_id = None
parent_id = None
course_id = None
enrollment_id = None
payment_id = None
attendance_id = None
feedback_id = None

def api_request(method, endpoint, json_data=None, headers=None):
    url = f'{BASE_URL}{endpoint}'
    try:
        if method.upper() == 'GET':
            response = session.get(url, headers=headers)
        elif method.upper() == 'POST':
            response = session.post(url, json=json_data, headers=headers)
        elif method.upper() == 'PUT':
            response = session.put(url, json=json_data, headers=headers)
        elif method.upper() == 'DELETE':
            response = session.delete(url, headers=headers)
        else:
            return None, f'不支持的 HTTP 方法: {method}'
        
        try:
            data = response.json()
        except:
            data = {'text': response.text}
        
        return response.status_code, data
    except Exception as e:
        return None, str(e)

print('='*60)
print('课外班报名系统 - 功能验证')
print('='*60)

print('\n【1】用户注册和认证系统')
print('-'*60)

# 注册管理员
status, data = api_request('POST', '/auth/register', {
    'username': 'admin_verify',
    'password': 'admin123',
    'name': '验证管理员',
    'phone': '13900000001',
    'email': 'admin@verify.com',
    'role': 'admin'
})
if status == 201:
    result.add_pass('注册管理员')
    admin_id = data['user']['id']
else:
    result.add_fail('注册管理员', f'状态码: {status}, 响应: {data}')

# 注册老师
status, data = api_request('POST', '/auth/register', {
    'username': 'teacher_verify',
    'password': 'teacher123',
    'name': '验证老师',
    'phone': '13900000002',
    'email': 'teacher@verify.com',
    'role': 'teacher'
})
if status == 201:
    result.add_pass('注册老师')
    teacher_id = data['user']['id']
else:
    result.add_fail('注册老师', f'状态码: {status}, 响应: {data}')

# 注册家长
status, data = api_request('POST', '/auth/register', {
    'username': 'parent_verify',
    'password': 'parent123',
    'name': '验证家长',
    'phone': '13900000003',
    'email': 'parent@verify.com',
    'role': 'parent'
})
if status == 201:
    result.add_pass('注册家长')
    parent_id = data['user']['id']
else:
    result.add_fail('注册家长', f'状态码: {status}, 响应: {data}')

# 管理员登录
status, data = api_request('POST', '/auth/login', {
    'username': 'admin_verify',
    'password': 'admin123'
})
if status == 200 and 'access_token' in data:
    result.add_pass('管理员登录')
    admin_token = data['access_token']
else:
    result.add_fail('管理员登录', f'状态码: {status}')

# 老师登录
status, data = api_request('POST', '/auth/login', {
    'username': 'teacher_verify',
    'password': 'teacher123'
})
if status == 200 and 'access_token' in data:
    result.add_pass('老师登录')
    teacher_token = data['access_token']
else:
    result.add_fail('老师登录', f'状态码: {status}')

# 家长登录
status, data = api_request('POST', '/auth/login', {
    'username': 'parent_verify',
    'password': 'parent123'
})
if status == 200 and 'access_token' in data:
    result.add_pass('家长登录')
    parent_token = data['access_token']
else:
    result.add_fail('家长登录', f'状态码: {status}')

# 获取个人资料
admin_headers = {'Authorization': f'Bearer {admin_token}'} if admin_token else {}
status, data = api_request('GET', '/auth/profile', headers=admin_headers)
if status == 200 and data.get('username') == 'admin_verify':
    result.add_pass('获取个人资料')
else:
    result.add_fail('获取个人资料', f'状态码: {status}')

print('\n【2】课程管理（管理员功能）')
print('-'*60)

if admin_token:
    # 创建课程
    status, data = api_request('POST', '/courses', {
        'name': 'Python 编程验证班',
        'description': '用于验证系统功能的测试课程',
        'teacher_id': teacher_id,
        'max_students': 10,
        'price_per_hour': 100.0,
        'total_hours': 20,
        'schedule': '每周六 10:00-12:00',
        'status': 'active'
    }, headers=admin_headers)
    if status == 201:
        result.add_pass('创建课程')
        course_id = data['course']['id']
    else:
        result.add_fail('创建课程', f'状态码: {status}, 响应: {data}')

    # 获取课程列表
    status, data = api_request('GET', '/courses', headers=admin_headers)
    if status == 200 and isinstance(data, list) and len(data) > 0:
        result.add_pass('获取课程列表')
    else:
        result.add_fail('获取课程列表', f'状态码: {status}')

    # 检查课程名额
    if course_id:
        status, data = api_request('GET', f'/courses/{course_id}/check-availability', headers=admin_headers)
        if status == 200 and 'available_slots' in data:
            result.add_pass('检查课程名额')
        else:
            result.add_fail('检查课程名额', f'状态码: {status}')

print('\n【3】在线报名（家长功能）')
print('-'*60)

parent_headers = {'Authorization': f'Bearer {parent_token}'} if parent_token else {}

if parent_token and course_id:
    # 家长报名
    status, data = api_request('POST', '/enrollments', {
        'course_id': course_id,
        'student_name': '测试小明',
        'student_age': 11
    }, headers=parent_headers)
    if status == 201:
        result.add_pass('家长报名课程')
        enrollment_id = data['enrollment']['id']
    else:
        result.add_fail('家长报名课程', f'状态码: {status}, 响应: {data}')

    # 查看自己的报名
    status, data = api_request('GET', '/enrollments/my-enrollments', headers=parent_headers)
    if status == 200 and isinstance(data, list):
        result.add_pass('家长查看自己的报名')
    else:
        result.add_fail('家长查看自己的报名', f'状态码: {status}')

print('\n【4】缴费退费（管理员功能）')
print('-'*60)

if admin_token and enrollment_id and parent_id:
    # 创建缴费记录
    status, data = api_request('POST', '/payments/create-payment', {
        'parent_id': parent_id,
        'enrollment_id': enrollment_id,
        'amount': 2000.0,
        'payment_method': '支付宝',
        'transaction_id': 'ALI20260429001',
        'notes': '验证测试缴费'
    }, headers=admin_headers)
    if status == 201:
        result.add_pass('创建缴费记录')
        payment_id = data['payment']['id']
    else:
        result.add_fail('创建缴费记录', f'状态码: {status}, 响应: {data}')

    # 确认缴费（自动增加课时）
    if payment_id:
        status, data = api_request('POST', f'/payments/{payment_id}/confirm', headers=admin_headers)
        if status == 200:
            result.add_pass('确认缴费（自动增加课时）')
        else:
            result.add_fail('确认缴费', f'状态码: {status}, 响应: {data}')

    # 验证缴费后报名状态已自动变为 ACTIVE
    status, data = api_request('GET', f'/enrollments/{enrollment_id}', headers=admin_headers)
    if status == 200 and data.get('status') == 'active':
        result.add_pass('缴费后报名状态自动变为 ACTIVE')
    else:
        result.add_fail('验证报名状态', f'状态码: {status}, 状态: {data.get("status")}')

print('\n【5】签到考勤（老师功能）')
print('-'*60)

teacher_headers = {'Authorization': f'Bearer {teacher_token}'} if teacher_token else {}

if teacher_token and enrollment_id:
    # 签到
    status, data = api_request('POST', '/attendance/check-in', {
        'enrollment_id': enrollment_id,
        'notes': '验证测试签到'
    }, headers=teacher_headers)
    if status == 201:
        result.add_pass('老师签到')
        attendance_id = data['attendance']['id']
    else:
        result.add_fail('老师签到', f'状态码: {status}, 响应: {data}')

    # 签退（自动扣减课时）
    if attendance_id:
        status, data = api_request('POST', f'/attendance/{attendance_id}/check-out', {
            'hours': 2
        }, headers=teacher_headers)
        if status == 200:
            result.add_pass('老师签退（自动扣减课时）')
        else:
            result.add_fail('老师签退', f'状态码: {status}, 响应: {data}')

print('\n【6】课时统计')
print('-'*60)

if parent_token:
    # 家长查看课时统计
    status, data = api_request('GET', '/hours/my-stats', headers=parent_headers)
    if status == 200:
        result.add_pass('家长查看课时统计')
    else:
        result.add_fail('家长查看课时统计', f'状态码: {status}')

print('\n【7】家长反馈')
print('-'*60)

if parent_token and course_id and enrollment_id:
    # 家长提交反馈
    status, data = api_request('POST', '/feedback', {
        'course_id': course_id,
        'enrollment_id': enrollment_id,
        'title': '系统验证测试反馈',
        'content': '这是一条用于验证系统功能的测试反馈。'
    }, headers=parent_headers)
    if status == 201:
        result.add_pass('家长提交反馈')
        feedback_id = data['feedback']['id']
    else:
        result.add_fail('家长提交反馈', f'状态码: {status}, 响应: {data}')

    # 管理员回复反馈
    if feedback_id and admin_token:
        status, data = api_request('POST', f'/feedback/{feedback_id}/reply', {
            'reply': '感谢您的反馈！系统验证测试通过。'
        }, headers=admin_headers)
        if status == 200:
            result.add_pass('管理员回复反馈')
        else:
            result.add_fail('管理员回复反馈', f'状态码: {status}, 响应: {data}')

print('\n【8】权限控制验证')
print('-'*60)

# 验证家长不能访问管理员功能
if parent_token:
    status, data = api_request('GET', '/auth/users', headers=parent_headers)
    if status == 403:
        result.add_pass('权限控制 - 家长无法访问管理员功能')
    else:
        result.add_fail('权限控制验证', f'期望状态码 403，实际: {status}')

# 验证老师不能访问管理员功能
if teacher_token:
    status, data = api_request('GET', '/auth/users', headers=teacher_headers)
    if status == 403:
        result.add_pass('权限控制 - 老师无法访问管理员功能')
    else:
        result.add_fail('权限控制验证', f'期望状态码 403，实际: {status}')

# 验证管理员可以访问所有功能
if admin_token:
    status, data = api_request('GET', '/auth/users', headers=admin_headers)
    if status == 200:
        result.add_pass('权限控制 - 管理员可以访问所有功能')
    else:
        result.add_fail('权限控制验证', f'期望状态码 200，实际: {status}')

# 输出最终结果
success = result.summary()

if success:
    print('\n' + '='*60)
    print('✅ 所有功能验证通过！')
    print('='*60)
    sys.exit(0)
else:
    print('\n' + '='*60)
    print('❌ 部分功能验证失败，请检查代码。')
    print('='*60)
    sys.exit(1)
