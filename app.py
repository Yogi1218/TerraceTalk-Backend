from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///terracetalk.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['JWT_SECRET_KEY'] = 'terracetalk-secret-2026'

db = SQLAlchemy(app)
CORS(app)
jwt = JWTManager(app)

# ─── MODELS ───────────────────────────────────────────────

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    predictions = db.relationship('Prediction', backref='user', lazy=True)

class Prediction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    team1 = db.Column(db.String(50), nullable=False)
    team2 = db.Column(db.String(50), nullable=False)
    score1 = db.Column(db.Integer, nullable=False)
    score2 = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'team1': self.team1,
            'team2': self.team2,
            'score': f"{self.score1}-{self.score2}",
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M')
        }

with app.app_context():
    db.create_all()

# ─── ROUTES ───────────────────────────────────────────────

@app.route('/')
def home():
    return 'TerraceTalk backend is running!'

# REGISTER
@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json()
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')

    if not all([username, email, password]):
        return jsonify({'error': 'All fields required'}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({'error': 'Email already registered'}), 409

    if User.query.filter_by(username=username).first():
        return jsonify({'error': 'Username already taken'}), 409

    hashed = generate_password_hash(password)
    user = User(username=username, email=email, password=hashed)
    db.session.add(user)
    db.session.commit()

    token = create_access_token(identity=str(user.id))
    return jsonify({
        'message': f'Welcome to TerraceTalk, {username}!',
        'token': token,
        'username': username
    }), 201

# LOGIN
@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    email = data.get('email')
    password = data.get('password')

    user = User.query.filter_by(email=email).first()

    if not user or not check_password_hash(user.password, password):
        return jsonify({'error': 'Invalid email or password'}), 401

    token = create_access_token(identity=str(user.id))
    return jsonify({
        'message': f'Welcome back, {user.username}!',
        'token': token,
        'username': user.username
    }), 200

# SAVE PREDICTION (requires login)
@app.route('/api/predict', methods=['POST'])
@jwt_required()
def predict():
    user_id = get_jwt_identity()
    data = request.get_json()

    team1 = data.get('team1')
    team2 = data.get('team2')
    score1 = data.get('score1')
    score2 = data.get('score2')

    if not all([team1, team2, score1 is not None, score2 is not None]):
        return jsonify({'error': 'Missing fields'}), 400

    prediction = Prediction(
        user_id=user_id,
        team1=team1,
        team2=team2,
        score1=score1,
        score2=score2
    )
    db.session.add(prediction)
    db.session.commit()

    return jsonify({
        'message': 'Prediction saved!',
        'prediction': prediction.to_dict()
    }), 201

# GET MY PREDICTIONS (requires login)
@app.route('/api/predictions', methods=['GET'])
@jwt_required()
def get_predictions():
    user_id = get_jwt_identity()
    predictions = Prediction.query.filter_by(user_id=user_id)\
        .order_by(Prediction.created_at.desc()).all()
    return jsonify([p.to_dict() for p in predictions])

# LEADERBOARD (public)
@app.route('/api/leaderboard', methods=['GET'])
def leaderboard():
    users = User.query.all()
    board = []
    for u in users:
        board.append({
            'username': u.username,
            'predictions': len(u.predictions)
        })
    board.sort(key=lambda x: x['predictions'], reverse=True)
    return jsonify(board[:10])

if __name__ == '__main__':
    app.run(debug=True)
