#!/usr/bin/env python3
"""
Demo Server for IDOR Testing
Simple server with vulnerable and secure endpoints for testing getOrders and getOrderDetail
"""

from flask import Flask, request, jsonify
from functools import wraps

app = Flask(__name__)

# Demo user database with credentials
USERS = {
    'user1': {
        'id': '123',
        'username': 'alice',
        'password': 'password123',
        'name': 'Alice',
        'email': 'alice@example.com',
        'token': 'token_user1_abc123'
    },
    'user2': {
        'id': '456',
        'username': 'bob',
        'password': 'password456',
        'name': 'Bob',
        'email': 'bob@example.com',
        'token': 'token_user2_xyz789'
    }
}

# Demo orders
ORDERS = {
    'order1': {'id': 'order1', 'userId': '123', 'items': ['item1', 'item2'], 'total': 150},
    'order2': {'id': 'order2', 'userId': '123', 'items': ['item3'], 'total': 50},
    'order3': {'id': 'order3', 'userId': '456', 'items': ['item4', 'item5'], 'total': 200},
    'order4': {'id': 'order4', 'userId': '456', 'items': ['item6'], 'total': 75}
}

# Helper function to get user from token
def get_user_from_token(token):
    """Get user information from authentication token"""
    if not token:
        return None
    
    # Remove 'Bearer ' prefix if present
    if token.startswith('Bearer '):
        token = token[7:]
    
    for username, user_data in USERS.items():
        if user_data['token'] == token:
            return user_data
    return None

# Authentication decorator
def require_auth(f):
    """Decorator to require authentication"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header:
            return jsonify({'error': 'Missing Authorization header'}), 401
        
        user = get_user_from_token(auth_header)
        if not user:
            return jsonify({'error': 'Invalid token'}), 401
        
        # Add user to request context
        request.current_user = user
        return f(*args, **kwargs)
    return decorated_function

# Secure authorization check (checks ownership)
def check_ownership(user_id):
    """Check if current user owns the resource"""
    current_user = getattr(request, 'current_user', None)
    if not current_user:
        return False
    return current_user['id'] == user_id

# ==================== AUTHENTICATION ENDPOINTS ====================

@app.route('/api/v1/auth/login', methods=['POST'])
def login():
    """Login endpoint - returns authentication token"""
    data = request.get_json()
    if not data:
        return jsonify({'error': 'Invalid request body'}), 400
    
    username = data.get('username')
    password = data.get('password')
    
    if not username or not password:
        return jsonify({'error': 'Username and password are required'}), 400
    
    # Find user by username
    user = None
    for username_key, user_data in USERS.items():
        if user_data.get('username') == username:
            user = user_data
            break
    
    if not user or user.get('password') != password:
        return jsonify({'error': 'Invalid credentials'}), 401
    
    return jsonify({
        'token': user['token'],
        'user': {
            'id': user['id'],
            'username': user['username'],
            'name': user['name'],
            'email': user['email']
        }
    }), 200

@app.route('/api/v1/auth/info', methods=['GET'])
@require_auth
def get_auth_info():
    """Get current authenticated user information"""
    current_user = getattr(request, 'current_user', None)
    if current_user:
        return jsonify({
            'user': {
                'id': current_user['id'],
                'name': current_user['name'],
                'email': current_user['email']
            }
        }), 200
    return jsonify({'error': 'Not authenticated'}), 401

# ==================== ORDER ENDPOINTS ====================

# getOrders - Returns orders for current user (no IDOR, correct behavior)
@app.route('/api/v1/orders', methods=['GET'])
@require_auth
def get_orders():
    """Get list of orders for current authenticated user"""
    current_user = getattr(request, 'current_user', None)
    
    if current_user:
        user_orders = [order for order_id, order in ORDERS.items() if order['userId'] == current_user['id']]
        return jsonify(user_orders), 200
    
    return jsonify([]), 200

# VULNERABLE: Path parameter IDOR - getOrderDetail
@app.route('/api/v1/orders/<order_id>', methods=['GET'])
@require_auth
def get_order_detail_vulnerable(order_id):
    """VULNERABLE ENDPOINT: Returns order details without checking ownership"""
    # Find order by ID (VULNERABLE - doesn't check if order belongs to current user)
    if order_id in ORDERS:
        order = ORDERS[order_id]
        # Add more details for demo
        order_detail = {
            **order,
            'status': 'completed',
            'createdAt': '2024-01-01T00:00:00Z',
            'shippingAddress': '123 Main St'
        }
        return jsonify(order_detail), 200
    return jsonify({'error': 'Order not found'}), 404

# SECURE: Path parameter with authorization check - getOrderDetail
@app.route('/api/v1/orders/<order_id>/secure', methods=['GET'])
@require_auth
def get_order_detail_secure(order_id):
    """SECURE ENDPOINT: Checks ownership before returning order details"""
    current_user = getattr(request, 'current_user', None)
    
    if order_id not in ORDERS:
        return jsonify({'error': 'Order not found'}), 404
    
    order = ORDERS[order_id]
    
    # Check if order belongs to current user
    if not current_user or order['userId'] != current_user['id']:
        return jsonify({'error': 'Access denied - Order does not belong to you'}), 403
    
    # Add more details for demo
    order_detail = {
        **order,
        'status': 'completed',
        'createdAt': '2024-01-01T00:00:00Z',
        'shippingAddress': '123 Main St'
    }
    return jsonify(order_detail), 200

# Health check endpoint
@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({'status': 'healthy'}), 200

# Root endpoint
@app.route('/', methods=['GET'])
def root():
    """Root endpoint with server information"""
    return jsonify({
        'name': 'IDOR Demo Server',
        'version': '1.0.0',
        'description': 'Simple demo server for testing IDOR vulnerabilities',
        'endpoints': {
            'authentication': [
                'POST /api/v1/auth/login',
                'GET /api/v1/auth/info'
            ],
            'vulnerable': [
                'GET /api/v1/orders/{orderId} - Returns order without ownership check'
            ],
            'secure': [
                'GET /api/v1/orders/{orderId}/secure - Validates ownership before returning'
            ],
            'normal': [
                'GET /api/v1/orders - Returns orders for current user'
            ]
        },
        'test_users': {
            'user1': {
                'id': '123',
                'username': 'alice',
                'password': 'password123',
                'token': 'token_user1_abc123',
                'orders': ['order1', 'order2']
            },
            'user2': {
                'id': '456',
                'username': 'bob',
                'password': 'password456',
                'token': 'token_user2_xyz789',
                'orders': ['order3', 'order4']
            }
        }
    }), 200

if __name__ == '__main__':
    print("=" * 70)
    print("IDOR Demo Server - Simple Version")
    print("=" * 70)
    print("\nServer is starting...")
    print("\nTest Users:")
    print("  User 1 (Alice):")
    print(f"    ID: 123")
    print(f"    Username: alice")
    print(f"    Password: password123")
    print(f"    Token: token_user1_abc123")
    print(f"    Orders: order1, order2")
    print("  User 2 (Bob):")
    print(f"    ID: 456")
    print(f"    Username: bob")
    print(f"    Password: password456")
    print(f"    Token: token_user2_xyz789")
    print(f"    Orders: order3, order4")
    print("\nEndpoints:")
    print("  Authentication:")
    print("    POST /api/v1/auth/login")
    print("    GET  /api/v1/auth/info")
    print("\n  Orders:")
    print("    GET /api/v1/orders - Get orders for current user")
    print("    GET /api/v1/orders/{orderId} - VULNERABLE (no ownership check)")
    print("    GET /api/v1/orders/{orderId}/secure - SECURE (validates ownership)")
    print("\n  Test IDOR:")
    print("    User1 với token_user1_abc123 gọi:")
    print("      GET /api/v1/orders/order3")
    print("    → Vulnerable: 200 OK (có thể xem order của User2)")
    print("    → Secure: 403 Forbidden (bị block)")
    print("\nServer will run on http://localhost:5000")
    print("=" * 70)
    print()
    
    app.run(host='0.0.0.0', port=5000, debug=True)
