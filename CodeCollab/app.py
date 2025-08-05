from flask import Flask, render_template, request, jsonify, session
from flask_sqlalchemy import SQLAlchemy
from flask_socketio import SocketIO, emit, join_room
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from langchain import HuggingFacePipeline
from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline
import torch
import docker
from code_executor import CodeExecutor
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///programming_hub.db'
db = SQLAlchemy(app)

# Initialize LLM
model_id = "facebook/opt-350m"  # Smaller open-source model for testing
tokenizer = AutoTokenizer.from_pretrained(model_id)
model = AutoModelForCausalLM.from_pretrained(model_id)
pipe = pipeline(
    "text-generation",
    model=model,
    tokenizer=tokenizer,
    max_length=512
)
llm = HuggingFacePipeline(pipeline=pipe)

# Initialize SocketIO and Docker
socketio = SocketIO(app)
docker_client = docker.from_client()
code_executor = CodeExecutor(docker_client)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    progress = db.Column(db.JSON)

class Challenge(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    test_cases = db.Column(db.JSON)
    points = db.Column(db.Integer, default=10)

class UserAchievement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    points = db.Column(db.Integer, default=0)
    badges = db.Column(db.JSON)

# Additional Models
class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    github_url = db.Column(db.String(200))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Discussion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    replies = db.relationship('DiscussionReply', backref='discussion', lazy=True)

class Mentor(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    skills = db.Column(db.JSON)
    availability = db.Column(db.JSON)
    rating = db.Column(db.Float, default=0.0)

class CodeReview(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.Text)
    language = db.Column(db.String(50))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    reviewer_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    status = db.Column(db.String(20), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/api/track-progress', methods=['POST'])
def track_progress():
    data = request.json
    user = User.query.filter_by(username=data['username']).first()
    if not user:
        user = User(username=data['username'], progress={})
        db.session.add(user)
    user.progress = data['progress']
    db.session.commit()
    return jsonify({"status": "success"})

@app.route('/api/generate-roadmap', methods=['POST'])
def generate_roadmap():
    data = request.json
    topic = data.get('topic', '')
    level = data.get('level', 'beginner')
    
    prompt = f"Create a learning roadmap for {topic} at {level} level:"
    response = llm(prompt)
    
    return jsonify({"roadmap": response})

@app.route('/api/get-help', methods=['POST'])
def get_help():
    data = request.json
    question = data.get('question', '')
    context = data.get('context', '')
    
    prompt = f"Question: {question}\nContext: {context}\nAnswer:"
    response = llm(prompt)
    
    return jsonify({"answer": response})

@app.route('/api/execute-code', methods=['POST'])
def execute_code():
    data = request.json
    code = data.get('code')
    language = data.get('language')
    result = code_executor.run(code, language)
    return jsonify(result)

@app.route('/api/submit-challenge', methods=['POST'])
def submit_challenge():
    data = request.json
    challenge_id = data.get('challenge_id')
    code = data.get('code')
    
    challenge = Challenge.query.get(challenge_id)
    results = code_executor.run_tests(code, challenge.test_cases)
    
    if results['all_passed']:
        achievement = UserAchievement.query.filter_by(user_id=data['user_id']).first()
        achievement.points += challenge.points
        db.session.commit()
    
    return jsonify(results)

# API Routes
@app.route('/api/projects', methods=['GET', 'POST'])
def handle_projects():
    if request.method == 'POST':
        data = request.json
        project = Project(
            title=data['title'],
            description=data['description'],
            github_url=data['github_url'],
            user_id=session['user_id']
        )
        db.session.add(project)
        db.session.commit()
        return jsonify({"status": "success"})
    else:
        projects = Project.query.all()
        return jsonify([{
            'id': p.id,
            'title': p.title,
            'description': p.description,
            'github_url': p.github_url
        } for p in projects])

@app.route('/api/discussions', methods=['GET', 'POST'])
def handle_discussions():
    if request.method == 'POST':
        data = request.json
        discussion = Discussion(
            title=data['title'],
            content=data['content'],
            user_id=session['user_id']
        )
        db.session.add(discussion)
        db.session.commit()
        return jsonify({"status": "success"})
    else:
        discussions = Discussion.query.all()
        return jsonify([{
            'id': d.id,
            'title': d.title,
            'content': d.content,
            'replies': len(d.replies)
        } for d in discussions])

@app.route('/api/mentors', methods=['GET'])
def get_mentors():
    skill = request.args.get('skill')
    query = Mentor.query
    if skill:
        query = query.filter(Mentor.skills.contains([skill]))
    mentors = query.all()
    return jsonify([{
        'id': m.id,
        'skills': m.skills,
        'rating': m.rating
    } for m in mentors])

@app.route('/api/code-reviews', methods=['GET', 'POST'])
def handle_code_reviews():
    if request.method == 'POST':
        data = request.json
        review = CodeReview(
            code=data['code'],
            language=data['language'],
            user_id=session['user_id']
        )
        db.session.add(review)
        db.session.commit()
        return jsonify({"status": "success"})
    else:
        reviews = CodeReview.query.filter_by(user_id=session['user_id']).all()
        return jsonify([{
            'id': r.id,
            'language': r.language,
            'status': r.status,
            'created_at': r.created_at.isoformat()
        } for r in reviews])

@socketio.on('join_room')
def handle_join_room(data):
    room = data['room']
    join_room(room)
    emit('user_joined', {'user': data['username']}, room=room)

@socketio.on('code_update')
def handle_code_update(data):
    emit('code_changed', data, room=data['room'])

# WebSocket events
@socketio.on('join_discussion')
def handle_join_discussion(data):
    room = f"discussion_{data['discussion_id']}"
    join_room(room)
    emit('user_joined', {'user': session['username']}, room=room)

@socketio.on('new_reply')
def handle_new_reply(data):
    room = f"discussion_{data['discussion_id']}"
    emit('reply_posted', data, room=room)

def get_recommendations(user_id):
    user = User.query.get(user_id)
    all_content = Challenge.query.all()
    
    vectorizer = TfidfVectorizer()
    content_matrix = vectorizer.fit_transform([c.description for c in all_content])
    
    user_vector = vectorizer.transform([user.progress.get('interests', '')])
    similarities = cosine_similarity(user_vector, content_matrix)
    
    return [all_content[i] for i in similarities.argsort()[0][-5:]]

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
