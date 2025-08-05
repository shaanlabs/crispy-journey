# CodeCollab Technical Documentation

## Code Implementation Details

### 1. Database Models
```python
# User Model
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    progress = db.Column(db.JSON)
    role = db.Column(db.String(20), default='user')

# Challenge Model
class Challenge(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    difficulty = db.Column(db.String(20))
    test_cases = db.Column(db.JSON)
    solution = db.Column(db.Text)
    category = db.Column(db.String(50))
    points = db.Column(db.Integer, default=10)

# Learning Path Model
class LearningPath(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200))
    steps = db.Column(db.JSON)
    category = db.Column(db.String(50))
    level = db.Column(db.String(20))
```

### 2. AI Integration
```python
# LLM Configuration
def initialize_llm():
    model_id = "facebook/opt-350m"
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    model = AutoModelForCausalLM.from_pretrained(
        model_id,
        device_map="auto",
        torch_dtype=torch.float16
    )
    
    pipe = pipeline(
        "text-generation",
        model=model,
        tokenizer=tokenizer,
        max_length=512,
        temperature=0.7,
        top_p=0.95
    )
    return HuggingFacePipeline(pipeline=pipe)

# Recommendation System
def generate_recommendations(user_id):
    user = User.query.get(user_id)
    completed_challenges = set(user.progress.get('completed_challenges', []))
    
    # Get user interests and skill level
    interests = user.progress.get('interests', [])
    skill_level = user.progress.get('skill_level', 'beginner')
    
    # Filter challenges
    available_challenges = Challenge.query.filter(
        Challenge.difficulty == skill_level,
        ~Challenge.id.in_(completed_challenges)
    ).all()
    
    # Calculate similarities
    vectorizer = TfidfVectorizer()
    challenge_matrix = vectorizer.fit_transform(
        [c.description for c in available_challenges]
    )
    
    user_vector = vectorizer.transform([' '.join(interests)])
    similarities = cosine_similarity(user_vector, challenge_matrix)
    
    # Return top 5 recommendations
    top_indices = similarities.argsort()[0][-5:][::-1]
    return [available_challenges[i] for i in top_indices]
```

### 3. Code Execution System
```python
class CodeExecutor:
    def __init__(self):
        self.docker_client = docker.from_client()
        self.language_configs = {
            'python': {
                'image': 'python:3.9-slim',
                'command': 'python',
                'file_ext': '.py'
            },
            'javascript': {
                'image': 'node:14-alpine',
                'command': 'node',
                'file_ext': '.js'
            },
            'java': {
                'image': 'openjdk:11-slim',
                'command': 'java',
                'file_ext': '.java'
            }
        }
    
    def execute_code(self, code, language, timeout=30):
        config = self.language_configs[language]
        container_name = f'codecollab_{uuid.uuid4().hex}'
        
        try:
            container = self.docker_client.containers.run(
                config['image'],
                command=f"{config['command']} /code/main{config['file_ext']}",
                volumes={
                    '/tmp/code': {'bind': '/code', 'mode': 'rw'}
                },
                name=container_name,
                detach=True,
                mem_limit='100m',
                network_disabled=True,
                cpu_period=100000,
                cpu_quota=25000
            )
            
            result = container.wait(timeout=timeout)
            logs = container.logs().decode()
            
            return {
                'output': logs,
                'exit_code': result['StatusCode'],
                'error': None if result['StatusCode'] == 0 else 'Execution failed'
            }
            
        except Exception as e:
            return {'error': str(e), 'output': None, 'exit_code': 1}
        
        finally:
            try:
                container.remove(force=True)
            except:
                pass
```

### 4. Real-time Collaboration
```javascript
// WebSocket Configuration
const socket = io({
    transports: ['websocket'],
    upgrade: false
});

// Room Management
function joinCodeRoom(roomId) {
    socket.emit('join_room', {
        room: roomId,
        username: currentUser
    });
    
    socket.on('user_joined', (data) => {
        console.log(`${data.username} joined the room`);
        updateParticipantsList(data);
    });
}

// Code Sync
function syncCode(code, roomId) {
    socket.emit('code_update', {
        room: roomId,
        code: code,
        user: currentUser,
        timestamp: Date.now()
    });
}

socket.on('code_changed', (data) => {
    if (data.user !== currentUser) {
        editor.setValue(data.code);
        editor.clearSelection();
    }
});
```

### 5. API Endpoints
```python
# Learning Path API
@app.route('/api/learning-paths', methods=['GET'])
def get_learning_paths():
    category = request.args.get('category')
    level = request.args.get('level')
    
    query = LearningPath.query
    if category:
        query = query.filter_by(category=category)
    if level:
        query = query.filter_by(level=level)
    
    paths = query.all()
    return jsonify([{
        'id': p.id,
        'title': p.title,
        'steps': p.steps,
        'category': p.category,
        'level': p.level
    } for p in paths])

# Progress Tracking API
@app.route('/api/progress', methods=['POST'])
@login_required
def update_progress():
    data = request.json
    user = User.query.get(current_user.id)
    
    if not user.progress:
        user.progress = {}
    
    user.progress.update({
        'completed_challenges': data.get('completed_challenges', []),
        'skill_level': data.get('skill_level', user.progress.get('skill_level')),
        'interests': data.get('interests', user.progress.get('interests', []))
    })
    
    db.session.commit()
    return jsonify({'status': 'success'})
```

### 6. Security Configuration
```python
# Security Settings
class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'your-secret-key'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///codecollab.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Security Headers
    SECURITY_HEADERS = {
        'Content-Security-Policy': "default-src 'self'",
        'X-Content-Type-Options': 'nosniff',
        'X-Frame-Options': 'SAMEORIGIN',
        'X-XSS-Protection': '1; mode=block'
    }
    
    # Rate Limiting
    RATELIMIT_DEFAULT = "100/hour"
    RATELIMIT_STORAGE_URL = "memory://"
```

### 7. Environment Variables
```bash
# .env file configuration
FLASK_APP=app.py
FLASK_ENV=development
SECRET_KEY=your-secure-secret-key
DATABASE_URL=postgresql://user:password@localhost/codecollab
REDIS_URL=redis://localhost:6379
AI_MODEL_PATH=models/opt-350m
MAX_WORKERS=4
DOCKER_HOST=unix:///var/run/docker.sock
```

These code examples provide a detailed look at the core components of CodeCollab. Each component is designed to be modular and maintainable.

For production deployment:
1. Use a production-grade database (PostgreSQL)
2. Set up Redis for session management
3. Configure proper security measures
4. Set up monitoring and logging
5. Use HTTPS with proper SSL certificates
6. Implement proper error handling and validation
