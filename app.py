"""
The Marriage Match
결혼 호환성 테스트 및 매칭 서비스 애플리케이션

이 애플리케이션은 사용자의 설문 응답을 기반으로 호환성을 계산하고
잠재적인 매칭 상대를 찾아주는 서비스를 제공합니다.
"""

# 표준 라이브러리 임포트
import os
import json
import uuid
from datetime import datetime, timedelta

# 서드파티 라이브러리 임포트
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_migrate import Migrate
from sqlalchemy import text
from werkzeug.security import check_password_hash, generate_password_hash
from openai import OpenAI

client = OpenAI(api_key=os.environ.get('OPENAI_API_KEY'))

# 로컬 모듈 임포트
from models import db, User, Question, SurveyResponse, Match, DealBreaker, ChatRoom, ChatMessage
from config import (
    APP_NAME, SECRET_KEY, RADIO_OPTIONS, SURVEY_QUESTIONS, 
    SQLALCHEMY_DATABASE_URI, SESSION_COOKIE_SECURE, SESSION_COOKIE_HTTPONLY,
    PERMANENT_SESSION_LIFETIME, OPENAI_API_KEY
)
from utils import (
    load_questions, save_survey_response, calculate_compatibility, 
    hash_password, check_password, get_user_responses, check_deal_breakers, 
    get_deal_breakers, save_deal_breakers, save_temp_survey_response, 
    get_temp_user_responses, finalize_responses, add_test_responses_for_user, 
    generate_test_responses, add_users, create_user
)
from compatibility_analyzer import (
    calculate_category_scores, get_compatibility_recommendations, 
    get_visualization_data
)

app = Flask(__name__)
app.secret_key = SECRET_KEY

# 데이터베이스 설정
app.config['SQLALCHEMY_DATABASE_URI'] = SQLALCHEMY_DATABASE_URI
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# 세션 보안 설정
app.config['SESSION_COOKIE_SECURE'] = SESSION_COOKIE_SECURE
app.config['SESSION_COOKIE_HTTPONLY'] = SESSION_COOKIE_HTTPONLY
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(seconds=PERMANENT_SESSION_LIFETIME)

# 데이터베이스 초기화
db.init_app(app)

# 마이그레이션 설정 추가
migrate = Migrate(app, db)

# 디렉토리 생성
os.makedirs('data', exist_ok=True)
os.makedirs('static/uploads', exist_ok=True)

# --------------------------
# 오류 핸들러
# --------------------------

@app.errorhandler(404)
def page_not_found(e):
    """404 페이지"""
    return render_template('errors/404.html'), 404

@app.errorhandler(500)
def internal_server_error(e):
    """500 페이지"""
    return render_template('errors/500.html'), 500

# --------------------------
# 페이지 라우트
# --------------------------

@app.route('/api/survey_responses', methods=['GET'])
def api_survey_responses():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': '로그인이 필요합니다.'}), 401
    user_id = session['user_id']
    responses = get_user_responses(user_id)
    return jsonify({'success': True, 'responses': responses})

# app.py에 추가 (다른 라우트 위에 추가하는 것이 좋습니다)
@app.context_processor
def utility_processor():
    def get_conflict_icon(area):
        """갈등 영역에 따른 아이콘 반환"""
        icons = {
            '가사 분담': 'home',
            '재정 관리': 'money-bill-wave',
            '의사소통': 'comments',
            '미래 계획': 'road',
            '가족 관계': 'users'
        }
        return icons.get(area, 'exclamation-circle')

    def get_category_icon(category):
        """카테고리에 따른 아이콘 반환"""
        icons = {
            '재정 관리와 가치관': 'money-bill-wave',
            '가사 분담과 집안일 스타일': 'home',
            '의사소통과 갈등 해결 방식': 'comments',
            '미래 계획과 목표 설정': 'road',
            '가족 관계와 사회적 교류': 'users',
            '자녀 양육 철학과 교육관': 'child',
            '개인 공간과 취미 활동': 'user',
            '스트레스 관리와 정서적 지원': 'heart'
        }
        return icons.get(category, 'star')

    def get_score_color(score):
        """점수에 따른 색상 코드 반환"""
        if score >= 90:
            return '#28a745'  # 녹색 (매우 좋음)
        elif score >= 75:
            return '#5cb85c'  # 연한 녹색 (좋음)
        elif score >= 60:
            return '#ffc107'  # 노란색 (보통)
        elif score >= 40:
            return '#f0ad4e'  # 주황색 (주의)
        else:
            return '#dc3545'  # 빨간색 (매우 낮음)

    return dict(
        get_category_icon=get_category_icon,
        get_score_color=get_score_color,
        get_conflict_icon=get_conflict_icon
    )

@app.route('/')
def home():
    """홈페이지 (Landing Page)"""
    return render_template('home.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    """로그인 페이지"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        # 데이터베이스에서 사용자 검증
        user = User.query.filter_by(username=username).first()

        if user and check_password(user.password, password):
            session['user_id'] = user.id
            flash('로그인되었습니다.')
            return redirect(url_for('dashboard'))
        else:
            flash('아이디 또는 비밀번호가 올바르지 않습니다.')

    return render_template('auth/login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    """회원가입 페이지"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        email = request.form.get('email')
        
        # 중복 사용자 확인
        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            flash('이미 존재하는 아이디입니다.')
            return render_template('auth/register.html')
        
        # 프로필 이미지 처리
        profile_image = None
        if 'profile_image' in request.files:
            file = request.files['profile_image']
            if file and file.filename:
                # 파일 확장자 검사
                allowed_extensions = {'png', 'jpg', 'jpeg', 'gif'}
                if '.' in file.filename and file.filename.rsplit('.', 1)[1].lower() in allowed_extensions:
                    # 파일명 생성 (username_timestamp.확장자)
                    filename = f"{username}_{int(datetime.now().timestamp())}.{file.filename.rsplit('.', 1)[1].lower()}"
                    # static/uploads 디렉토리에 저장
                    file.save(os.path.join('static/uploads', filename))
                    profile_image = f"uploads/{filename}"
        
        # 새 사용자 추가
        new_user = User(
            id=str(uuid.uuid4()),
            username=username,
            email=email,
            password=hash_password(password),
            profile_image=profile_image
        )
        db.session.add(new_user)
        db.session.commit()
        
        flash('회원가입이 완료되었습니다. 로그인해주세요.')
        return redirect(url_for('login'))
        
    return render_template('auth/register.html')

@app.route('/logout')
def logout():
    """로그아웃"""
    session.pop('user_id', None)
    flash('로그아웃되었습니다.')
    return redirect(url_for('home'))

@app.route('/survey', methods=['GET', 'POST'])
def survey():
    """설문 페이지"""
    # 로그인 확인
    if 'user_id' not in session:
        flash('로그인이 필요합니다.')
        return redirect(url_for('login'))

    user_id = session['user_id']

    # 선택된 카테고리
    selected_category = request.args.get('category', None)

    # 질문 로드
    questions = load_questions()

    # 모든 카테고리 목록 생성 (중복 제거)
    categories = []
    for q in questions:
        category = q.category if hasattr(q, 'category') else q['category']
        if category not in categories:
            categories.append(category)

    # 완료된 카테고리 계산
    completed_categories = []
    final_responses = get_user_responses(user_id)

    for category in categories:
        category_questions = [q for q in questions if (q.category if hasattr(q, 'category') else q['category']) == category]
        category_question_ids = [str(q.id if hasattr(q, 'id') else q['id']) for q in category_questions]

        # 해당 카테고리의 모든 질문에 응답했는지 확인
        if all(q_id in final_responses for q_id in category_question_ids):
            completed_categories.append(category)

    # 선택된 카테고리가 없으면 카테고리 선택 화면 표시
    if not selected_category:
        return render_template('survey/survey.html',
                             categories=categories,
                             completed_categories=completed_categories,
                             selected_category=None)

    # 선택된 카테고리의 질문만 필터링
    current_questions = []
    for q in questions:
        q_category = q.category if hasattr(q, 'category') else q['category']
        if q_category == selected_category:
            current_questions.append(q)

    # 진행률 계산 - 카테고리별 진행률
    category_questions_ids = [q.id if hasattr(q, 'id') else q['id'] for q in current_questions]
    final_responses = get_user_responses(user_id)
    answered_count = sum(1 for q_id in category_questions_ids if str(q_id) in final_responses)
    progress = int((answered_count / len(current_questions)) * 100) if current_questions else 0

    # 기존 응답 로드 (최종 응답과 임시 응답 모두)
    temp_responses = get_temp_user_responses(user_id)
    final_responses = get_user_responses(user_id)
    if temp_responses:
        saved_answers = {str(k): int(v) for k, v in temp_responses.items() if k.isdigit()}
    else:
        saved_answers = {str(k): int(v) for k, v in final_responses.items() if k.isdigit()}

    # 기존 필수 조건 로드
    deal_breakers = get_deal_breakers(user_id)

    # POST 요청 처리 (설문 제출)
    if request.method == 'POST':
        # 응답 수집
        responses = {}
        for q in current_questions:
            q_id = str(q.id if hasattr(q, 'id') else q['id'])
            answer = request.form.get(f'q{q_id}')
            if answer:
                responses[q_id] = answer

        # 응답 저장 (최종 응답으로)
        for q_id, answer in responses.items():
            # 기존 응답이 있는지 확인
            existing_response = SurveyResponse.query.filter_by(
                user_id=user_id,
                question_id=q_id
            ).first()

            if existing_response:
                # 기존 응답 업데이트
                existing_response.answer = int(answer)
                existing_response.is_temp = False
            else:
                # 새로운 응답 생성
                new_response = SurveyResponse(
                    user_id=user_id,
                    question_id=int(q_id),
                    answer=int(answer),
                    is_temp=False
                )
                db.session.add(new_response)

        # 변경사항 저장
        db.session.commit()

        # 현재 카테고리의 질문 ID 목록
        current_question_ids = [q.id if hasattr(q, 'id') else q['id'] for q in current_questions]

        # 필수 조건 수집 및 저장
        new_deal_breakers = {}
        for q in current_questions:
            q_id = str(q.id if hasattr(q, 'id') else q['id'])

            if request.form.get(f'deal_breaker_{q_id}'):
                acceptable_answers = []

                for opt in RADIO_OPTIONS:
                    opt_value = str(opt[0])
                    if request.form.get(f'acceptable_{q_id}_{opt_value}'):
                        acceptable_answers.append(opt_value)

                reason = request.form.get(f'reason_{q_id}', '')

                new_deal_breakers[q_id] = {
                    'acceptable_answers': acceptable_answers,
                    'reason': reason
                }

        merged_deal_breakers = {**deal_breakers}

        for q in current_questions:
            q_id = str(q.id if hasattr(q, 'id') else q['id'])
            if q_id in new_deal_breakers:
                merged_deal_breakers[q_id] = new_deal_breakers[q_id]
            elif q_id in merged_deal_breakers:
                del merged_deal_breakers[q_id]

        save_deal_breakers(user_id, merged_deal_breakers)

        # 설문 완료 확인
        final_responses = get_user_responses(user_id)
        if len(final_responses) >= len(questions):
            flash('설문이 완료되었습니다!')
            return redirect(url_for('dashboard'))

        # 버튼 동작에 따른 리다이렉션
        action = request.form.get('action')
        if action == 'save_and_exit':
            flash(f'{selected_category} 카테고리에 대한 설문이 저장되었습니다.', 'success')
            return redirect(url_for('dashboard'))
        else:  # save_and_category
            flash(f'{selected_category} 카테고리에 대한 설문이 저장되었습니다. 다른 카테고리를 선택하세요.', 'success')
            return redirect(url_for('survey'))

    return render_template('survey/survey.html', 
                          current_questions=current_questions,
                          radio_options=RADIO_OPTIONS,
                          categories=categories,
                          selected_category=selected_category,
                          progress=progress,
                          saved_answers=saved_answers,
                          deal_breakers=deal_breakers)

def has_completed_survey(user_id):
    """사용자가 설문을 완료했는지 확인"""
    # 전체 질문 수 계산
    total_questions = Question.query.count()

    # 사용자가 응답한 질문 수 계산
    user_responses = get_user_responses(user_id)

    # 완료 기준: 최소한 하나 이상의 카테고리에 대해 응답해야 함
    return len(user_responses) > 0

@app.route('/dashboard')
def dashboard():
    """대시보드 페이지 - 사용자의 매칭 결과와 호환성 정보를 표시"""
    # 로그인 확인
    if 'user_id' not in session:
        flash('로그인이 필요합니다.')
        return redirect(url_for('login'))

    user_id = session['user_id']

    # 사용자 정보 가져오기
    user = db.session.get(User, user_id)
    if not user:
        flash('사용자 정보를 찾을 수 없습니다.')
        return redirect(url_for('logout'))

    # 사용자가 설문을 완료했는지 확인
    survey_completed = has_completed_survey(user_id)

    # 매칭 가능한 다른 사용자들 조회
    other_users = User.query.filter(User.id != user_id).all()

    # 각 사용자와의 호환성 계산
    matches = []
    excluded_matches = []

    # 카테고리 목록 정의
    categories = [
        '재정 관리와 가치관',
        '가사 분담과 집안일 스타일',
        '의사소통과 갈등 해결 방식',
        '미래 계획과 목표 설정',
        '가족 관계와 사회적 교류',
        '자녀 양육 철학과 교육관',
        '개인 공간과 취미 활동',
        '스트레스 관리와 정서적 지원',
        '가치관',
        '생활 습관'
    ]

    priority_category = user.priority_category if user else None

    for other_user in other_users:
        # 필수 조건 검사
        is_compatible, reason = check_deal_breakers(user_id, other_user.id)
        # 카테고리별 점수 계산
        category_scores = calculate_category_scores(user_id, other_user.id)
        valid_scores = [v for v in category_scores.values() if v is not None]
        if valid_scores:
            compatibility_score = round(sum(valid_scores) / 8, 1)
        else:
            compatibility_score = 0
        # 우선순위 카테고리 점수
        if priority_category:
            priority_score = category_scores.get(priority_category, 0)
        else:
            priority_score = 0
        match_info = {
            "id": other_user.id,
            "username": other_user.username,
            "profile_image": other_user.profile_image,
            "compatibility": compatibility_score,
            "category_scores": category_scores,
            "priority_score": priority_score
        }
        if is_compatible:
            matches.append(match_info)
        else:
            match_info['exclusion_reason'] = reason
            excluded_matches.append(match_info)

    # 정렬 기준: 전체 호환성 내림차순, 동점 시 우선순위 카테고리 점수 내림차순
    matches.sort(key=lambda x: (
        -x["compatibility"] if x["compatibility"] is not None else 0,
        -x["priority_score"] if x["priority_score"] is not None else 0
    ))

    # 상위 5개만 선택 (UI에 표시할 매칭 수 제한)
    matches = matches[:5]

    # [추가] 매칭별 레이더 차트 HTML 자동 생성
    import plotly.graph_objects as go
    import os
    os.makedirs('static', exist_ok=True)
    for match in matches:
        r = list(match["category_scores"].values())
        theta = list(match["category_scores"].keys())
        fig = go.Figure()
        fig.add_trace(go.Scatterpolar(
            r=r,
            theta=theta,
            fill='toself',
            name='카테고리별 호환성',
            line=dict(color='rgba(54,162,235,1)'),
            fillcolor='rgba(54,162,235,0.2)'
        ))
        fig.update_layout(
            polar=dict(
                radialaxis=dict(
                    visible=True,
                    range=[0, 100],
                    tickvals=[0, 20, 40, 60, 80, 100],
                    ticktext=['0', '20', '40', '60', '80', '100']
                )
            ),
            showlegend=False,
            margin=dict(t=20, b=20, l=20, r=20),
        )
        fig.write_html(f'static/match_radar_{match["id"]}.html')

    # 알림 수
    notification_count = len(excluded_matches) if excluded_matches else 0

    return render_template('dashboard/dashboard.html',
                          user={'username': user.username, 'profile_image': user.profile_image},
                          matches=matches,
                          excluded_matches=excluded_matches,
                          notification_count=notification_count,
                          survey_completed=survey_completed,
                          categories=categories)

@app.route('/profile')
def profile():
    """프로필 페이지 - 사용자 정보와 설문 응답 요약 표시"""
    # 로그인 확인
    if 'user_id' not in session:
        flash('로그인이 필요합니다.')
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    
    # 사용자 정보 가져오기
    user = User.query.get(user_id)
    if not user:
        flash('사용자 정보를 찾을 수 없습니다.')
        return redirect(url_for('logout'))
    
    user_info = {
        'username': user.username,
        'email': user.email,
        'joined_date': user.created_at.strftime('%Y-%m-%d'),
        'profile_image': user.profile_image  # 프로필 이미지 정보 추가
    }
    
    # 실제 설문 응답에 기반한 카테고리별 점수 계산
    survey_results = {}
    
    # 모든 질문 가져오기
    questions = Question.query.all()
    question_categories = {}
    for q in questions:
        question_categories[str(q.id)] = q.category
    
    # 사용자 응답 가져오기
    user_responses = get_user_responses(user_id)
    
    # 카테고리별 응답 그룹화 및 평균 계산
    category_responses = {}
    for q_id, answer in user_responses.items():
        category = question_categories.get(q_id)
        if not category:
            continue
            
        if category not in category_responses:
            category_responses[category] = []
            
        # 응답을 0-100 스케일로 변환 (1-5 응답 기준)
        normalized_score = (int(answer) - 1) * 25  # 1→0, 2→25, 3→50, 4→75, 5→100
        category_responses[category].append(normalized_score)
    
    # 카테고리별 평균 계산
    for category, scores in category_responses.items():
        if scores:
            survey_results[category] = sum(scores) / len(scores)
        else:
            survey_results[category] = 0
    
    return render_template('profile.html', 
                         user=user_info, 
                         results=survey_results,
                         survey_completed=has_completed_survey(user_id))

@app.route('/match/<match_id>')
def match_detail(match_id):
    """매칭 상세 페이지 - 특정 매칭 사용자와의 호환성 상세 정보 표시"""
    # 로그인 확인
    if 'user_id' not in session:
        flash('로그인이 필요합니다.')
        return redirect(url_for('login'))

    user_id = session['user_id']

    # 현재 사용자 정보
    user = db.session.get(User, user_id)
    if not user:
        flash('사용자 정보를 찾을 수 없습니다.')
        return redirect(url_for('logout'))

    # 매칭 대상 사용자 가져오기
    match_user_obj = db.session.get(User, match_id)
    if not match_user_obj:
        flash('존재하지 않는 매칭입니다.')
        return redirect(url_for('dashboard'))

    match_user = {
        "id": match_user_obj.id,
        "name": match_user_obj.username
    }

    # 호환성 계산
    compatibility_result = calculate_category_scores(user_id, match_user["id"])
    recommendations = get_compatibility_recommendations(compatibility_result)
    visualization_data = get_visualization_data(compatibility_result)

    return render_template(
        'match/detail.html', 
        match_id=match_id,
        match_user=match_user,
        user=user,
        compatibility=compatibility_result,
        recommendations=recommendations,
        visualization=visualization_data
    )

# A봇과 B봇을 위한 별도의 프롬프트 생성
def create_bot_prompt(name, persona, is_bot_a, chat_history):
    role = 'A' if is_bot_a else 'B'
    # 채팅 내역을 최근 5개로 제한
    recent_chat = '\n'.join(chat_history.split('\n')[-5:]) if chat_history else ""
    chat_context = f"\n\n[최근 대화 내역]\n{recent_chat}" if recent_chat else ""
    
    # 페르소나 정보 간소화
    simplified_persona = '\n'.join(persona.split('\n')[:5])  # 상위 5개 응답만 사용
    
    return f"""너는 {name}의 페르소나를 가진 AI 봇이야. 
{simplified_persona}
너는 {name}의 성격과 가치관을 따라 대화해야 해.
너는 {role} 역할을 맡고 있어.{chat_context}

이전 대화를 참고해서 자연스럽게 대화를 이어가되, 서로를 존중하는 태도로 대화해."""

# 중재 시뮬레이션 페이지 수정
@app.route('/mediation')
def mediation():
    if 'user_id' not in session:
        flash('로그인이 필요합니다.')
        return redirect(url_for('login'))

    user_id = session['user_id']
    partner_id = request.args.get('partner_id')
    if not partner_id:
        flash('상대방 정보가 없습니다.')
        return redirect(url_for('dashboard'))

    # 사용자 정보
    user = db.session.get(User, user_id)
    partner = db.session.get(User, partner_id)
    if not user or not partner:
        flash('사용자 정보를 찾을 수 없습니다.')
        return redirect(url_for('dashboard'))

    # 설문 응답 가져오기
    user_responses = get_user_responses(user_id)
    partner_responses = get_user_responses(partner_id)

    # 설문 응답을 바탕으로 페르소나 프롬프트 생성
    def persona_prompt(name, responses):
        questions = Question.query.all()
        qmap = {str(q.id): q.text for q in questions}
        summary = '\n'.join([
            f"- {qmap.get(str(qid), '질문없음')}: {ans}" for qid, ans in responses.items()
        ])
        return f"{name}의 성격 및 가치관:\n{summary}"

    user_persona = persona_prompt(user.username, user_responses)
    partner_persona = persona_prompt(partner.username, partner_responses)

    # 실제 채팅 내역 불러오기 (최신 10개로 제한)
    chat_room = ChatRoom.query.filter(
        ((ChatRoom.user1_id == user_id) & (ChatRoom.user2_id == partner_id)) |
        ((ChatRoom.user1_id == partner_id) & (ChatRoom.user2_id == user_id))
    ).first()
    chat_history = []
    if chat_room:
        messages = ChatMessage.query.filter_by(chat_room_id=chat_room.id).order_by(ChatMessage.created_at.desc()).limit(10).all()
        for msg in reversed(messages):
            sender = 'A' if msg.sender_id == user_id else 'B'
            chat_history.append(f"{sender}: {msg.content}")
    chat_history_text = '\n'.join(chat_history)

    # A봇과 B봇 생성
    bot_a = OpenAI(api_key=os.environ.get('OPENAI_API_KEY'))
    bot_b = OpenAI(api_key=os.environ.get('OPENAI_API_KEY'))

    # 페르소나 정보 간소화 (상위 3개 응답만 사용)
    def simplify_persona(persona):
        return '\n'.join(persona.split('\n')[:3])

    # 각 봇의 프롬프트 생성 (간소화된 내용)
    bot_a_prompt = f"""너는 {user.username}의 페르소나를 가진 AI 봇이야.
{simplify_persona(user_persona)}
너는 A 역할을 맡고 있어.

[최근 대화]
{chat_history_text}

자연스럽게 대화를 이어가되, 서로를 존중하는 태도로 대화해.
설문조사와 연관된 내용이면 참고하고, 아니면 자연스럽게 대화해.

대화할 때는 다음 형식을 따라줘:
A: (대화 내용만 작성)

응답은 2-3문장으로 간단하게 해"""

    bot_b_prompt = f"""너는 {partner.username}의 페르소나를 가진 AI 봇이야.
{simplify_persona(partner_persona)}
너는 B 역할을 맡고 있어.

[최근 대화]
{chat_history_text}

자연스럽게 대화를 이어가되, 서로를 존중하는 태도로 대화해.
설문조사와 연관된 내용이면 참고하고, 아니면 자연스럽게 대화해.

대화할 때는 다음 형식을 따라줘:
B: (대화 내용만 작성)

응답은 2-3문장으로 간단하게 해"""

    # 대화 시뮬레이션
    conversation = []
    messages_a = [{"role": "system", "content": bot_a_prompt}]
    messages_b = [{"role": "system", "content": bot_b_prompt}]

    # 첫 번째 대화 시작 - 실제 채팅 내역의 마지막 메시지를 기반으로
    if chat_history:
        last_message = chat_history[-1]  # 마지막 메시지
        initial_prompt = f"이전 대화를 바탕으로 대화를 이어가세요: {last_message}"
    else:
        initial_prompt = "서로의 생각과 경험을 나누며 대화를 시작해보세요."
    
    messages_a.append({"role": "user", "content": initial_prompt})
    
    for i in range(3):  # 3턴의 대화
        # A봇의 응답
        response_a = bot_a.chat.completions.create(
            model="gpt-4o",
            messages=messages_a[-5:],  # 최근 5개 메시지 사용
            max_tokens=300,
            temperature=0.7
        )
        a_response = response_a.choices[0].message.content.strip()
        # A: 접두사 제거
        if a_response.startswith('A:'):
            a_response = a_response[2:].strip()
        conversation.append({
            'sender': 'A',
            'name': user.username,
            'content': a_response
        })
        messages_a.append({"role": "assistant", "content": a_response})
        messages_b.append({"role": "user", "content": a_response})

        # B봇의 응답
        response_b = bot_b.chat.completions.create(
            model="gpt-4o",
            messages=messages_b[-5:],  # 최근 5개 메시지 사용
            max_tokens=300,
            temperature=0.7
        )
        b_response = response_b.choices[0].message.content.strip()
        # B: 접두사 제거
        if b_response.startswith('B:'):
            b_response = b_response[2:].strip()
        conversation.append({
            'sender': 'B',
            'name': partner.username,
            'content': b_response
        })
        messages_b.append({"role": "assistant", "content": b_response})
        messages_a.append({"role": "user", "content": b_response})

    # 중재자 AI가 대화를 분석하고 조언
    conversation_text = '\n'.join([f"{msg['sender']}: {msg['content']}" for msg in conversation])
    mediator_prompt = f"""너는 결혼 매칭 서비스의 중재자 AI야. 
아래 실제 사용자들의 대화와 AI 시뮬레이션 대화를 분석해줘.

[실제 사용자들의 대화]
{chat_history_text}

[AI 시뮬레이션 대화]
{conversation_text}

다음 형식으로 답변해줘:
1. "실제 대화 분석:
   - A의 성향: [실제 대화에서 보이는 A의 성향/특징]
   - B의 성향: [실제 대화에서 보이는 B의 성향/특징]
   - 갈등의 원인: [실제 대화에서 발견된 갈등의 구체적인 원인]"

2. "AI 시뮬레이션을 통한 해결 방안:
   - 대화 개선 전략: [AI 시뮬레이션에서 제시된 효과적인 대화 방식]
   - 구체적인 해결 방법: 어떻게 화해할지 구체적인 액션을 줘

각 항목은 2-3문장으로 간단명료하게 작성해주세요."""

    mediator_response = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": mediator_prompt}
        ],
        max_tokens=500,
        temperature=0.7
    )

    return render_template(
        'mediation.html',
        user=user,
        partner=partner,
        conversation=conversation,
        mediation=mediator_response.choices[0].message.content
    )

@app.route('/settings')
def settings():
    """설정 페이지"""
    # 구현 코드
    return render_template('settings.html')

@app.route('/notifications')
def notifications():
    """알림 페이지"""
    # 구현 코드
    return render_template('notifications.html')

@app.route('/update_existing_responses')
def update_existing_responses():
    # 보안을 위해 관리자만 접근 가능하도록 제한
    if 'user_id' not in session:
        return "로그인이 필요합니다.", 401

    # 모든 기존 응답을 최종 응답으로 표시
    SurveyResponse.query.update({SurveyResponse.is_temp: False})
    db.session.commit()

    return "기존 응답이 모두 최종 응답으로 업데이트되었습니다."

@app.route('/save_survey_temp', methods=['POST'])
def save_survey_temp():
    """설문 임시저장 처리"""
    # 로그인 확인
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': '로그인이 필요합니다.'})

    user_id = session['user_id']

    try:
        # 응답 수집
        responses = {}
        for key, value in request.form.items():
            # q로 시작하는 키만 처리 (질문 응답)
            if key.startswith('q') and value:
                q_id = key[1:]  # q 제거하고 질문 ID 추출
                responses[q_id] = value

        # 임시 응답 저장
        save_temp_survey_response(user_id, responses)

        # 필수 조건 수집 및 저장
        deal_breakers = get_deal_breakers(user_id)

        for key, value in request.form.items():
            if key.startswith('deal_breaker_') and value:
                q_id = key.split('_')[-1]

                acceptable_answers = []
                for opt in RADIO_OPTIONS:
                    opt_value = str(opt[0])
                    if request.form.get(f'acceptable_{q_id}_{opt_value}'):
                        acceptable_answers.append(opt_value)

                reason = request.form.get(f'reason_{q_id}', '')

                deal_breakers[q_id] = {
                    'acceptable_answers': acceptable_answers,
                    'reason': reason
                }

        save_deal_breakers(user_id, deal_breakers)

        # 임시저장 시간
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        return jsonify({
            'success': True, 
            'message': f'마지막 저장 시간: {now}'
        })

    except Exception as e:
        print(f"임시저장 오류: {e}")
        return jsonify({'success': False, 'message': f'저장 중 오류가 발생했습니다: {str(e)}'})

def reset_database():
    """데이터베이스 재설정 및 초기화"""
    # 데이터베이스 연결 확인
    engine = db.engine

    # 데이터베이스 종류 확인
    is_sqlite = 'sqlite' in str(engine.url)
    is_mysql = 'mysql' in str(engine.url)

    with engine.connect() as connection:
        # 트랜잭션 시작
        connection.execute(text("BEGIN"))
        try:
            # 기존 테이블 삭제 (순서 중요: 외래 키 제약조건 때문에)
            if is_sqlite:
                connection.execute(text("PRAGMA foreign_keys = OFF;"))

            connection.execute(text("DROP TABLE IF EXISTS chat_messages;"))
            connection.execute(text("DROP TABLE IF EXISTS chat_rooms;"))
            connection.execute(text("DROP TABLE IF EXISTS matches;"))
            connection.execute(text("DROP TABLE IF EXISTS survey_responses;"))
            connection.execute(text("DROP TABLE IF EXISTS questions;"))
            connection.execute(text("DROP TABLE IF EXISTS users;"))

            if is_sqlite:
                connection.execute(text("PRAGMA foreign_keys = ON;"))

            # 테이블 생성
            if is_sqlite:
                # SQLite용 테이블 생성
                connection.execute(text("""
                    CREATE TABLE users (
                        id VARCHAR(36) PRIMARY KEY,
                        username VARCHAR(100) NOT NULL,
                        email VARCHAR(100) NOT NULL,
                        password VARCHAR(255) NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    );
                """))

                connection.execute(text("""
                    CREATE TABLE chat_rooms (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user1_id VARCHAR(36) NOT NULL,
                        user2_id VARCHAR(36) NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (user1_id) REFERENCES users(id) ON DELETE CASCADE,
                        FOREIGN KEY (user2_id) REFERENCES users(id) ON DELETE CASCADE
                    );
                """))

                connection.execute(text("""
                    CREATE TABLE chat_messages (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        chat_room_id INTEGER NOT NULL,
                        sender_id VARCHAR(36) NOT NULL,
                        content TEXT NOT NULL,
                        is_ai BOOLEAN DEFAULT FALSE,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (chat_room_id) REFERENCES chat_rooms(id) ON DELETE CASCADE,
                        FOREIGN KEY (sender_id) REFERENCES users(id) ON DELETE CASCADE
                    );
                """))

                connection.execute(text("""
                    CREATE TABLE survey_responses (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id VARCHAR(36) NOT NULL,
                        question_id INTEGER NOT NULL,
                        answer INTEGER NOT NULL,
                        is_temp BOOLEAN DEFAULT 1,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                        FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
                    );
                """))

                connection.execute(text("""
                    CREATE TABLE matches (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user1_id VARCHAR(36) NOT NULL,
                        user2_id VARCHAR(36) NOT NULL,
                        compatibility_score REAL NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (user1_id) REFERENCES users(id) ON DELETE CASCADE,
                        FOREIGN KEY (user2_id) REFERENCES users(id) ON DELETE CASCADE
                    );
                """))

                # SQLite 트리거 생성
                connection.execute(text("""
                    CREATE TRIGGER IF NOT EXISTS update_survey_responses_updated_at
                    AFTER UPDATE ON survey_responses
                    FOR EACH ROW
                    BEGIN
                        UPDATE survey_responses SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
                    END;
                """))

            elif is_mysql:
                # MySQL용 테이블 생성
                connection.execute(text("""
                    CREATE TABLE users (
                        id VARCHAR(36) PRIMARY KEY,
                        username VARCHAR(100) NOT NULL,
                        email VARCHAR(100) NOT NULL,
                        password VARCHAR(255) NOT NULL,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    );
                """))

                connection.execute(text("""
                    CREATE TABLE chat_rooms (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        user1_id VARCHAR(36) NOT NULL,
                        user2_id VARCHAR(36) NOT NULL,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (user1_id) REFERENCES users(id) ON DELETE CASCADE,
                        FOREIGN KEY (user2_id) REFERENCES users(id) ON DELETE CASCADE
                    );
                """))

                connection.execute(text("""
                    CREATE TABLE chat_messages (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        chat_room_id INT NOT NULL,
                        sender_id VARCHAR(36) NOT NULL,
                        content TEXT NOT NULL,
                        is_ai BOOLEAN DEFAULT FALSE,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (chat_room_id) REFERENCES chat_rooms(id) ON DELETE CASCADE,
                        FOREIGN KEY (sender_id) REFERENCES users(id) ON DELETE CASCADE
                    );
                """))

                connection.execute(text("""
                    CREATE TABLE survey_responses (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        user_id VARCHAR(36) NOT NULL,
                        question_id INT NOT NULL,
                        answer INT NOT NULL,
                        is_temp BOOLEAN DEFAULT TRUE,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                        FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
                    );
                """))

                connection.execute(text("""
                    CREATE TABLE matches (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        user1_id VARCHAR(36) NOT NULL,
                        user2_id VARCHAR(36) NOT NULL,
                        compatibility_score FLOAT NOT NULL,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (user1_id) REFERENCES users(id) ON DELETE CASCADE,
                        FOREIGN KEY (user2_id) REFERENCES users(id) ON DELETE CASCADE
                    );
                """))

            # 트랜잭션 커밋
            connection.execute(text("COMMIT"))

            # 초기 데이터 삽입 (별도의 트랜잭션)
            initialize_database()

            return True
        except Exception as e:
            # 오류 발생 시 롤백
            connection.execute(text("ROLLBACK"))
            print("데이터베이스 재설정 중 오류 발생:", e)
            raise e

@app.route('/reset_database', methods=['GET'])
def reset_db_route():
    """데이터베이스 재설정 엔드포인트"""
    # 보안을 위해 개발 환경에서만 접근 가능하도록 제한
    if app.debug:
        try:
            reset_database()
            flash('데이터베이스가 성공적으로 재설정되었습니다.')
            return redirect(url_for('home'))
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500
    else:
        return jsonify({'success': False, 'error': '이 기능은 개발 환경에서만 사용 가능합니다.'}), 403

def create_user(username, email, password):
    """새로운 사용자 동적 생성"""
    # 중복 사용자 확인
    existing_user = User.query.filter_by(username=username).first()
    if existing_user:
        return None, "이미 존재하는 아이디입니다."

    # 새 사용자 추가
    new_user = User(
        id=str(uuid.uuid4()),
        username=username,
        email=email,
        password=hash_password(password)
    )
    db.session.add(new_user)
    db.session.commit()

    return new_user, None

@app.route('/chat')
def chat():
    if 'user_id' not in session:
        flash('로그인이 필요합니다.', 'danger')
        return redirect(url_for('login'))

    user_id = session['user_id']
    user = db.session.get(User, user_id)
    partner_id = request.args.get('partner_id')
    
    return render_template('chat/chat.html', user=user, partner_id=partner_id)

@app.route('/api/chat/create', methods=['POST'])
def create_chat_room():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': '로그인이 필요합니다.'}), 401

    data = request.get_json()
    partner_id = data.get('partner_id')
    user_id = session['user_id']

    if not partner_id:
        return jsonify({'success': False, 'message': 'partner_id가 필요합니다.'}), 400

    # 파트너 ID가 유효한지 확인
    partner = db.session.get(User, partner_id)
    if not partner:
        return jsonify({'success': False, 'message': '존재하지 않는 사용자입니다.'}), 404

    # 기존 채팅방 찾기 (user1_id와 user2_id의 순서는 상관없이)
    existing_room = db.session.query(ChatRoom).filter(
        db.or_(
            db.and_(ChatRoom.user1_id == user_id, ChatRoom.user2_id == partner_id),
            db.and_(ChatRoom.user1_id == partner_id, ChatRoom.user2_id == user_id)
        )
    ).order_by(ChatRoom.created_at.desc()).first()

    if existing_room:
        return jsonify({'success': True, 'room_id': existing_room.id})

    # 새 채팅방 생성 (항상 user1_id를 더 작은 ID로 설정)
    user1_id = min(user_id, partner_id)
    user2_id = max(user_id, partner_id)
    
    new_room = ChatRoom(
        user1_id=user1_id,
        user2_id=user2_id
    )
    db.session.add(new_room)
    db.session.commit()

    return jsonify({'success': True, 'room_id': new_room.id})

@app.route('/api/chat/<room_id>/messages')
def get_messages(room_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': '로그인이 필요합니다.'})
    
    try:
        # 채팅방 존재 여부 확인
        chat_room = ChatRoom.query.get(room_id)
        if not chat_room:
            return jsonify({'success': False, 'error': '채팅방을 찾을 수 없습니다.'})
        
        # 사용자가 채팅방의 참여자인지 확인
        if session['user_id'] not in [chat_room.user1_id, chat_room.user2_id]:
            return jsonify({'success': False, 'error': '접근 권한이 없습니다.'})
        
        # 메시지 조회 (created_at 기준 오름차순 정렬)
        messages = ChatMessage.query.filter_by(chat_room_id=room_id).order_by(ChatMessage.created_at.asc()).all()
        
        # 메시지 포맷팅
        formatted_messages = []
        for msg in messages:
            formatted_messages.append({
                'id': msg.id,
                'sender_id': msg.sender_id,
                'content': msg.content,
                'created_at': msg.created_at.strftime('%Y-%m-%d %H:%M:%S')
            })
        
        return jsonify({
            'success': True,
            'messages': formatted_messages
        })
    except Exception as e:
        print(f"메시지 조회 중 오류 발생: {str(e)}")
        return jsonify({'success': False, 'error': '메시지를 불러오는 중 오류가 발생했습니다.'})

@app.route('/api/chat/<room_id>/send', methods=['POST'])
def send_message(room_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': '로그인이 필요합니다.'})
    
    try:
        # 채팅방 존재 여부 확인
        chat_room = ChatRoom.query.get(room_id)
        if not chat_room:
            return jsonify({'success': False, 'error': '채팅방을 찾을 수 없습니다.'})
        
        # 사용자가 채팅방의 참여자인지 확인
        if session['user_id'] not in [chat_room.user1_id, chat_room.user2_id]:
            return jsonify({'success': False, 'error': '접근 권한이 없습니다.'})
        
        data = request.get_json()
        content = data.get('content')
        
        if not content:
            return jsonify({'success': False, 'error': '메시지 내용이 필요합니다.'})
        
        # 현재 시간을 명시적으로 설정
        current_time = datetime.now()
        
        # 새 메시지 생성
        new_message = ChatMessage(
            chat_room_id=room_id,
            sender_id=session['user_id'],
            content=content,
            created_at=current_time
        )
        
        db.session.add(new_message)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': {
                'id': new_message.id,
                'sender_id': new_message.sender_id,
                'content': new_message.content,
                'created_at': new_message.created_at.strftime('%Y-%m-%d %H:%M:%S')
            }
        })
    except Exception as e:
        db.session.rollback()
        print(f"메시지 전송 중 오류 발생: {str(e)}")
        return jsonify({'success': False, 'error': '메시지 전송 중 오류가 발생했습니다.'})

# --------------------------
# 카테고리 우선순위 선택 라우트
# --------------------------

@app.route('/category-priority', methods=['GET', 'POST'])
def category_priority():
    """카테고리 우선순위 선택 페이지"""
    if 'user_id' not in session:
        flash('로그인이 필요합니다.')
        return redirect(url_for('login'))

    user_id = session['user_id']
    user = db.session.get(User, user_id)

    # 카테고리 목록
    categories = [
        '재정 관리와 가치관',
        '가사 분담과 집안일 스타일',
        '의사소통과 갈등 해결 방식',
        '미래 계획과 목표 설정',
        '가족 관계와 사회적 교류',
        '자녀 양육 철학과 교육관',
        '개인 공간과 취미 활동',
        '스트레스 관리와 정서적 지원',
        '가치관',
        '생활 습관'
    ]

    if request.method == 'POST':
        selected = request.form.get('priority_category')
        if selected:
            user.priority_category = selected
            db.session.commit()
            flash(f'가장 중요한 카테고리로 "{selected}"이(가) 설정되었습니다.', 'success')
            return redirect(url_for('dashboard'))

    return render_template('category_priority.html', 
                         categories=categories,
                         current_priority=user.priority_category if user else None)

@app.route('/update_profile_image', methods=['POST'])
def update_profile_image():
    """프로필 이미지 업데이트"""
    if 'user_id' not in session:
        flash('로그인이 필요합니다.')
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    if not user:
        flash('사용자 정보를 찾을 수 없습니다.')
        return redirect(url_for('logout'))
    
    if 'profile_image' in request.files:
        file = request.files['profile_image']
        if file and file.filename:
            # 파일 확장자 검사
            allowed_extensions = {'png', 'jpg', 'jpeg', 'gif'}
            if '.' in file.filename and file.filename.rsplit('.', 1)[1].lower() in allowed_extensions:
                # 기존 이미지 삭제
                if user.profile_image:
                    try:
                        os.remove(os.path.join('static', user.profile_image))
                    except:
                        pass
                
                # 새 파일명 생성
                filename = f"{user.username}_{int(datetime.now().timestamp())}.{file.filename.rsplit('.', 1)[1].lower()}"
                # static/uploads 디렉토리에 저장
                file.save(os.path.join('static/uploads', filename))
                user.profile_image = f"uploads/{filename}"
                db.session.commit()
                flash('프로필 이미지가 업데이트되었습니다.')
            else:
                flash('지원하지 않는 이미지 형식입니다.')
    
    return redirect(url_for('profile'))

# --------------------------
# 애플리케이션 실행
# --------------------------
if __name__ == '__main__':
    # 기본 테스트 사용자 데이터 - 개발 환경에서만 사용
    if os.environ.get('FLASK_ENV') == 'development':
        default_users = [
            {"username": "test_user1", "email": "test1@example.com", "password": "password123"},
            {"username": "test_user2", "email": "test2@example.com", "password": "password123"},
            {"username": "test_user3", "email": "test3@example.com", "password": "password123"}
        ]

        # 앱 컨텍스트에서 초기화 함수 실행
        with app.app_context():
            # 테스트 사용자 추가
            initialize_database(default_users)
            print("개발 환경: 테스트 사용자가 초기화되었습니다.")
    else:
        # 프로덕션 환경에서는 기본 DB 구조만 초기화
        with app.app_context():
            initialize_database()
            print("프로덕션 환경: 데이터베이스 구조가 초기화되었습니다.")

    # 디버그 모드 설정 (프로덕션에서는 False로 설정해야 함)
    debug_mode = os.environ.get('FLASK_ENV') == 'development'

    # 애플리케이션 실행
    app.run(debug=debug_mode, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))

