import os,re,random,subprocess,tempfile
from datetime import date
from functools import lru_cache
from flask import Flask, render_template, redirect, url_for, request, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from config import Config
from models.recommendation import get_recommendations

app=Flask(__name__); app.config.from_object(Config)
db=SQLAlchemy(app); login_manager=LoginManager(app); login_manager.login_view='login'
for folder in ('videos','images'): os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], folder), exist_ok=True)

class User(UserMixin, db.Model):
    id=db.Column(db.Integer, primary_key=True); username=db.Column(db.String(150), unique=True, nullable=False)
    email=db.Column(db.String(150), unique=True, nullable=False); password=db.Column(db.String(200), nullable=False)
    learning_style=db.Column(db.String(50), default='Visual', nullable=False); xp=db.Column(db.Integer, default=0)

class Course(db.Model):
    id=db.Column(db.Integer, primary_key=True); title=db.Column(db.String(150), nullable=False)
    category=db.Column(db.String(100), nullable=False, default='General')
    difficulty=db.Column(db.String(50), nullable=False, default='Beginner')
    style_type=db.Column(db.String(50), nullable=False, default='Visual')
    description=db.Column(db.Text, nullable=False)

@login_manager.user_loader
def load_user(user_id): return db.session.get(User, int(user_id))

@lru_cache(maxsize=1)
def get_whisper_model():
    import whisper
    return whisper.load_model('tiny')

def transcribe_video_file(video_path):
    audio_file=tempfile.NamedTemporaryFile(suffix='.wav', delete=False); audio_path=audio_file.name; audio_file.close()
    command=['ffmpeg','-y','-i',video_path,'-vn','-acodec','pcm_s16le','-ar','16000','-ac','1',audio_path]
    try:
        result=subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode!=0: raise ValueError('This video does not contain a readable audio track. Please upload a video with clear spoken audio.')
        if not os.path.exists(audio_path) or os.path.getsize(audio_path)==0: raise ValueError('No audio was found in this video. Please upload a video with speech.')
        return get_whisper_model().transcribe(audio_path).get('text','').strip()
    finally:
        if os.path.exists(audio_path): os.remove(audio_path)

def extract_key_points(text, concept=''):
    clean_concept=concept.strip(); clean_text=text.strip()
    if not clean_concept and not clean_text: return []
    sentences=[s.strip() for s in re.split(r'(?<=[.!?])\s+', clean_text) if len(s.strip())>20]
    keyword_pattern=re.compile(r'\b(important|key|main|concept|definition|example|process|steps?|uses?|benefits?|advantages?|disadvantages?|types?|features?|because|therefore|means|refers)\b', re.I)
    selected=[f'Main concept: {clean_concept}'] if clean_concept else []
    priority=[s for s in sentences if keyword_pattern.search(s)]
    selected.extend(priority[:max(0,5-len(selected))])
    for s in sentences:
        if len(selected)>=5: break
        if s not in selected: selected.append(s)
    return selected

def read_image_text(image_path):
    try:
        import pytesseract
        from PIL import Image, ImageFilter
    except ImportError:
        return None
    try:
        image = Image.open(image_path).convert('L')
        image = image.filter(ImageFilter.MedianFilter())
        image = image.point(lambda x: 0 if x < 140 else 255, '1')
        return pytesseract.image_to_string(image, lang='eng').strip() or None
    except Exception:
        return None

def analyze_image_file(image_path, filename, concept=''):
    detected_text = read_image_text(image_path)
    if detected_text:
        return (
            'Text was detected in the image. Here is the extracted content and generated key points.',
            extract_key_points(detected_text, concept),
            detected_text,
        )
    if concept:
        return (
            f'No readable text was detected. Using the provided topic "{concept}" to generate key points.',
            extract_key_points('', concept),
            '',
        )
    return (
        'No readable text was found in the image. Upload a clearer image or add a concept/topic for analysis.',
        [],
        '',
    )

QUIZ_BANK=[{'q':'What does AI stand for?','a':'Artificial Intelligence','options':['Artificial Intelligence','Automated Information','Advanced Internet','Actual Insight']},{'q':'Which framework is used to build this website?','a':'Flask','options':['Flask','Django','React','Laravel']},{'q':'What does CSS mainly control?','a':'Page styling','options':['Page styling','Database storage','Password hashing','Server routing']},{'q':'What does SQLAlchemy help with?','a':'Working with database models','options':['Working with database models','Editing videos','Drawing icons','Sending CSS']},{'q':'What does flash() show?','a':'A temporary user message','options':['A temporary user message','A database table','A video frame','A Python import']},{'q':'What does render_template return?','a':'An HTML response','options':['An HTML response','A Python package','A password hash','A database engine']},{'q':'What is a key point?','a':'An important idea from the content','options':['An important idea from the content','A file path only','A random answer','A color code']},{'q':'What does a leaderboard usually show?','a':'Users ranked by score','options':['Users ranked by score','Only CSS files','Server folders','Uploaded images']}]

def is_weekend(today=None): return (today or date.today()).weekday() in (5,6)

def generate_weekend_quiz(today=None):
    current_day=today or date.today(); rng=random.Random(f'smartlearning-{current_day.isocalendar()[0]}-{current_day.isocalendar()[1]}')
    questions=[q.copy() for q in QUIZ_BANK]; rng.shuffle(questions); selected=questions[:8]
    for i,q in enumerate(selected, start=1):
        opts=q['options'][:]; rng.shuffle(opts); q['id']=i; q['options']=opts
    return selected

@app.route('/')
def index(): return render_template('index.html')

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method=='POST':
        username=request.form['username']; email=request.form['email']; password=request.form['password']
        if User.query.filter_by(email=email).first(): flash('Email already registered. Please login or use another email.', 'danger'); return redirect(url_for('register'))
        db.session.add(User(username=username, email=email, password=generate_password_hash(password))); db.session.commit(); flash('Registration successful! Please login.', 'success'); return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method=='POST':
        user=User.query.filter_by(email=request.form['email']).first()
        if user and check_password_hash(user.password, request.form['password']): login_user(user); return redirect(url_for('dashboard'))
        flash('Login failed. Check your credentials.', 'danger')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout(): logout_user(); return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard(): return render_template('dashboard.html', user=current_user)

@app.route('/profile', methods=['GET','POST'])
@login_required
def profile():
    if request.method=='POST':
        current_user.username=request.form['username']; current_user.email=request.form['email']; current_user.learning_style=request.form['learning_style']; db.session.commit(); flash('Profile updated successfully.', 'success'); return redirect(url_for('profile'))
    return render_template('profile.html', user=current_user)

@app.route('/courses')
@login_required
def courses():
    if not Course.query.first(): db.session.add(Course(title='Introduction to Flask & AI', category='Programming', difficulty='Beginner', style_type='Visual', description='Learn how to build intelligent web apps.')); db.session.commit()
    all_courses=[{'title':c.title,'category':c.category,'difficulty':c.difficulty,'style_type':c.style_type,'description':c.description} for c in Course.query.all()]
    return render_template('courses.html', courses=get_recommendations(current_user.learning_style, all_courses))

@app.route('/recommendation', methods=['GET','POST'])
@login_required
def recommendation():
    if request.method=='POST':
        answers=[request.form.get('q1'), request.form.get('q2')]; style_map={'V':'Visual','R':'Read/Write','K':'Kinesthetic'}; selected=max(set(answers), key=answers.count) if answers else 'V'; current_user.learning_style=style_map[selected]; db.session.commit(); flash(f'Learning style updated to {current_user.learning_style}.', 'success'); return redirect(url_for('courses'))
    return render_template('recommendation.html')

@app.route('/video-text', methods=['GET','POST'])
@app.route('/video-to-text', methods=['GET','POST'])
@login_required
def video_to_text():
    transcript=key_points=error=None; concept=''
    if request.method=='POST' and 'video' in request.files:
        file=request.files['video']; concept=request.form.get('concept','').strip()
        if file.filename!='':
            filename=secure_filename(file.filename); video_path=os.path.join(app.config['UPLOAD_FOLDER'],'videos',filename); file.save(video_path)
            try:
                transcript=transcribe_video_file(video_path); key_points=extract_key_points(transcript or '', concept) if transcript else []
                if not transcript: error='No speech was detected in this video.'
            except ValueError as exc: error=str(exc); key_points=extract_key_points('', concept)
            except Exception: error='Transcription could not run right now. Make sure the Whisper model is downloaded and try again with a video that has clear spoken audio.'; key_points=extract_key_points('', concept)
    return render_template('video_to_text.html', transcript=transcript, key_points=key_points, error=error, concept=concept)

@app.route('/image-analyze', methods=['GET','POST'])
@app.route('/image-analysis', methods=['GET','POST'])
@login_required
def image_analysis():
    analysis=None; key_points=[]; detected_text=''; concept=''; error=None
    if request.method=='POST' and 'image' in request.files:
        file=request.files['image']; concept=request.form.get('concept','').strip()
        if file.filename!='':
            filename=secure_filename(file.filename); image_path=os.path.join(app.config['UPLOAD_FOLDER'],'images',filename); file.save(image_path)
            analysis, key_points, detected_text = analyze_image_file(image_path, filename, concept)
            if not analysis:
                error='Image analysis could not be completed. Please try another image or add a topic.'
    return render_template('image_analysis.html', analysis=analysis, key_points=key_points, detected_text=detected_text or '', concept=concept, error=error)

@app.route('/quiz', methods=['GET','POST'])
@login_required
def quiz():
    if not is_weekend(): return render_template('quiz.html', questions=[], quiz_open=False)
    questions=generate_weekend_quiz();
    if request.method=='POST':
        score=sum(1 for q in questions if request.form.get(f"q_{q['id']}")==q['a']); accuracy=round((score/len(questions))*100,2) if questions else 0; current_user.xp+=score; db.session.commit(); return render_template('result.html', score=score, total=len(questions), accuracy=accuracy)
    return render_template('quiz.html', questions=questions, quiz_open=True)

@app.route('/leaderboard')
@login_required
def leaderboard(): return render_template('leaderboard.html', users=User.query.order_by(User.xp.desc()).limit(10).all())

@app.cli.command('init-db')
def init_db(): db.create_all(); print('Database tables initialized successfully!')

if __name__=='__main__':
    with app.app_context(): db.create_all()
    app.run(debug=True)
