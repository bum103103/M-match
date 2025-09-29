from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import uuid

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    username = db.Column(db.String(100), unique=True, nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    profile_image = db.Column(db.String(255))  # 프로필 이미지 경로 저장 필드
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    priority_category = db.Column(db.String(100))  # 우선순위 카테고리 필드 추가
    
    survey_responses = db.relationship('SurveyResponse', backref='user', lazy=True)
    
    def __repr__(self):
        return f"User(id='{self.id}', username='{self.username}', email='{self.email}')"

class Question(db.Model):
    __tablename__ = 'questions'
    
    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(100), nullable=False)
    text = db.Column(db.Text, nullable=False)
    
    def __repr__(self):
        return f"Question(id={self.id}, category='{self.category}')"

class SurveyResponse(db.Model):
    __tablename__ = 'survey_responses'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey('questions.id'), nullable=False)
    answer = db.Column(db.Integer, nullable=False)
    is_temp = db.Column(db.Boolean, default=True)  # 임시저장 상태 필드
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f"SurveyResponse(user_id='{self.user_id}', question_id={self.question_id}, answer={self.answer}, is_temp={self.is_temp})"

class Match(db.Model):
    __tablename__ = 'matches'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user1_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    user2_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    compatibility_score = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user1 = db.relationship('User', foreign_keys=[user1_id])
    user2 = db.relationship('User', foreign_keys=[user2_id])
    
    def __repr__(self):
        return f"Match(id={self.id}, user1_id='{self.user1_id}', user2_id='{self.user2_id}', compatibility_score={self.compatibility_score})"
    
    
class DealBreaker(db.Model):
    __tablename__ = 'deal_breakers'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey('questions.id', ondelete='CASCADE'), nullable=False)
    acceptable_answers = db.Column(db.Text, nullable=False)  # JSON 문자열로 저장
    reason = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    user = db.relationship('User', backref=db.backref('deal_breakers', lazy=True))
    question = db.relationship('Question', backref=db.backref('deal_breakers', lazy=True))
    
    def __repr__(self):
        return f"DealBreaker(user_id='{self.user_id}', question_id={self.question_id})"

class ChatRoom(db.Model):
    __tablename__ = 'chat_rooms'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user1_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    user2_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user1 = db.relationship('User', foreign_keys=[user1_id])
    user2 = db.relationship('User', foreign_keys=[user2_id])
    messages = db.relationship('ChatMessage', backref='chat_room', lazy=True)

    def __repr__(self):
        return f"ChatRoom(id={self.id}, user1_id='{self.user1_id}', user2_id='{self.user2_id}')"

class ChatMessage(db.Model):
    __tablename__ = 'chat_messages'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    chat_room_id = db.Column(db.Integer, db.ForeignKey('chat_rooms.id'), nullable=False)
    sender_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    is_ai = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    sender = db.relationship('User', foreign_keys=[sender_id])

    def __repr__(self):
        return f"ChatMessage(id={self.id}, chat_room_id={self.chat_room_id}, sender_id='{self.sender_id}')"