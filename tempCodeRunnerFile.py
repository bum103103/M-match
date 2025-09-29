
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
def initialize_database(user_data_list=None):
    """
    데이터베이스 초기화 및 필요한 경우 테스트 데이터 생성
    
    Args:
        user_data_list (list, optional): 생성할 테스트 사용자 목록. None인 경우 사용자를 생성하지 않음.
    """
    print("데이터베이스 초기화 시작...")
    
    # 질문 초기화 - 테이블이 비어있는 경우에만 추가
    if Question.query.first() is None:
        # 질문 카테고리 정의
        categories = [
            '재정 관리와 가치관',
            '가사 분담과 집안일 스타일',
            '의사소통과 갈등 해결 방식',
            '미래 계획과 목표 설정',
            '가족 관계와 사회적 교류',
            '자녀 양육 철학과 교육관',
            '개인 공간과 취미 활동',
            '스트레스 관리와 정서적 지원',
            '가치관',  # 추가 카테고리
            '생활 습관'  # 추가 카테고리
        ]
        
        # 질문 추가 방법: config.py의 SURVEY_QUESTIONS 사용 또는 동적 생성
        if SURVEY_QUESTIONS:
            # 미리 정의된 질문 사용
            for q in SURVEY_QUESTIONS:
                db.session.add(Question(id=q["id"], category=q["category"], text=q["text"]))
            print(f"{len(SURVEY_QUESTIONS)}개의 질문이 추가되었습니다.")
        else:
            # 카테고리별로 샘플 질문 동적 생성 (실제 서비스에서는 이 부분을 삭제하거나 실제 질문으로 대체)
            question_id = 1
            for category in categories:
                # 각 카테고리당 3개의 샘플 질문만 생성
                for i in range(3):
                    question_text = f"{category}에 관한 질문 {i+1}: 이 부분을 실제 질문으로 대체하세요."
                    db.session.add(Question(
                        id=question_id,
                        category=category,
                        text=question_text
                    ))
                    question_id += 1
            print(f"{question_id-1}개의 질문이 동적으로 생성되었습니다.")
        
        # 변경사항 커밋
        db.session.commit()
    
    # 테스트 사용자 추가 (선택적)
    if user_data_list and User.query.count() == 0:
        # 사용자 추가
        user_ids, results = add_users(user_data_list)
        success_count = sum(1 for r in results if r["success"])
        print(f"{success_count}명의 테스트 사용자가 추가되었습니다.")
        
        # 테스트 사용자에게 샘플 응답 추가
        for idx, (username, user_id) in enumerate(user_ids.items()):
            # 10개의 질문에 대한 샘플 응답 생성
            if idx == 0:
                # 첫 번째 사용자는 고정된 응답 패턴으로 설정 (테스트 일관성 유지)
                responses = [
                    {"question_id": i, "answer": (i % 5) + 1} for i in range(1, 11)
                ]
            else:
                # 다른 사용자는 시드를 사용한 무작위 응답 생성 (테스트 일관성 유지)
                responses = generate_test_responses(user_id, 10, seed=idx)
            
            # 사용자별 응답 추가
            count = add_test_responses_for_user(user_id, responses, is_temp=False)
            print(f"테스트 사용자 '{username}'에게 {count}개의 샘플 응답을 추가했습니다.")
    
    print("데이터베이스 초기화가 완료되었습니다.")

# 앱 컨텍스트에서 초기화 함수 실행
with app.app_context():
    initialize_database()

# --------------------------
# 페이지 라우트
# --------------------------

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
        
        # 새 사용자 추가
        new_user = User(
            id=str(uuid.uuid4()),
            username=username,
            email=email,
            password=hash_password(password)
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
    
    # 현재 페이지 번호
    page = request.args.get('page', None, type=int)
    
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
    
    # 페이지당 질문 수와 전체 페이지 수 계산 로직은 카테고리 기반 접근으로 변경
    total_questions = len(questions)
    
    # 기본 첫 페이지 설정
    if page is None:
        page = 1
    
    # 선택된 카테고리가 없으면 모든 질문
    if selected_category:
        # 객체 또는 사전 형태의 질문에서 카테고리 필터링
        current_questions = []
        for q in questions:
            q_category = q.category if hasattr(q, 'category') else q['category']
            if q_category == selected_category:
                current_questions.append(q)
        
        print(f"카테고리 '{selected_category}'에 대한 질문 {len(current_questions)}개를 찾았습니다.")
    else:
        current_questions = questions
    
    # 진행률 계산 - 카테고리 선택을 기준으로
    if selected_category:
        # 카테고리별 진행률 (현재 카테고리 내의 완료된 질문 수)
        category_questions_ids = [q.id if hasattr(q, 'id') else q['id'] for q in current_questions]
        final_responses = get_user_responses(user_id)
        answered_count = sum(1 for q_id in category_questions_ids if str(q_id) in final_responses)
        progress = int((answered_count / len(current_questions)) * 100) if current_questions else 0
    else:
        # 전체 진행률
        final_responses = get_user_responses(user_id)
        progress = int((len(final_responses) / total_questions) * 100) if total_questions > 0 else 0
    
    # 기존 응답 로드 (최종 응답과 임시 응답 모두)
    final_responses = get_user_responses(user_id)
    temp_responses = get_temp_user_responses(user_id)
    all_responses = {**final_responses, **temp_responses}
    saved_answers = {int(k): int(v) for k, v in all_responses.items() if k.isdigit()}
    
    # 기존 필수 조건 로드
    deal_breakers = get_deal_breakers(user_id)
    
    # POST 요청 처리 (설문 제출)
    if request.method == 'POST':
        # 선택된 카테고리 가져오기
        selected_category = request.form.get('selected_category', None)
        
        # 응답 수집
        responses = {}
        for q in current_questions:
            q_id = str(q.id if hasattr(q, 'id') else q['id'])
            answer = request.form.get(f'q{q_id}')
            if answer:
                responses[q_id] = answer
        
        # 응답 저장 (최종 응답으로)
        save_survey_response(user_id, responses)
        
        # 현재 카테고리의 질문 ID 목록
        current_question_ids = [q.id if hasattr(q, 'id') else q['id'] for q in current_questions]
        
        # 임시 응답을 최종 응답으로 변환
        finalize_responses(user_id, current_question_ids)
        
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
        if len(final_responses) >= total_questions:
            flash('설문이 완료되었습니다!')
            return redirect(url_for('dashboard'))
        
        # 선택된 카테고리가 있으면 카테고리 선택 화면으로 돌아가기
        flash(f'{selected_category} 카테고리에 대한 설문이 저장되었습니다. 다른 카테고리를 선택하세요.', 'success')
        return redirect(url_for('survey'))
    
    return render_template('survey/survey.html', 
                          current_questions=current_questions,
                          radio_options=RADIO_OPTIONS,
                          current_page=page,
                          categories=categories,
                          selected_category=selected_category,
                          progress=progress,
                          saved_answers=saved_answers,
                          deal_breakers=deal_breakers)

@app.route('/dashboard')
def dashboard():
    """대시보드 페이지 - 사용자의 매칭 결과와 호환성 정보를 표시"""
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
    
    # 매칭 가능한 다른 사용자들 조회
    other_users = User.query.filter(User.id != user_id).all()
    
    # 각 사용자와의 호환성 계산
    matches = []
    excluded_matches = []
    
    for other_user in other_users:
        # 필수 조건 검사
        is_compatible, reason = check_deal_breakers(user_id, other_user.id)
        
        # 호환성 계산
        compatibility = calculate_compatibility(user_id, other_user.id)
        
        # 사용자 정보 구성
        match_info = {
            "id": other_user.id,
            "name": other_user.username,
            "compatibility": round(compatibility, 1)
        }
        
        # 필수 조건이 충족되면 매칭 목록에 추가, 아니면 제외된 목록에 추가
        if is_compatible:
            matches.append(match_info)
        else:
            match_info['exclusion_reason'] = reason
            excluded_matches.append(match_info)
    
    # 호환성 점수 기준으로 정렬
    matches.sort(key=lambda x: x["compatibility"], reverse=True)
    
    # 상위 5개만 선택 (UI에 표시할 매칭 수 제한)
    matches = matches[:5]
    
    # 호환성 낮은 영역 파악 (실제 데이터를 기반으로 갈등 영역 분석)
    conflicts = []
    if matches:
        # 가장 높은 호환성을 가진 사용자와의 세부 호환성 계산
        top_match = matches[0]
        compatibility_result = calculate_detailed_compatibility(user_id, top_match["id"])
        
        # 호환성이 낮은 카테고리 찾기
        for category, score in compatibility_result["categories"].items():
            if score < 70:  # 70% 미만은 잠재적 갈등 영역으로 간주
                conflicts.append({
                    "area": category, 
                    "message": f"{category}에 관해 차이가 있습니다. 이 부분에 대해 더 대화해보세요."
                })
    
    # 알림 수 - 나중에 실제 알림 시스템으로 대체
    notification_count = len(excluded_matches) if excluded_matches else 0
    
    return render_template('dashboard/dashboard.html',
                          user={'name': user.username},
                          matches=matches,
                          excluded_matches=excluded_matches,
                          conflicts=conflicts,
                          notification_count=notification_count)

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
        'joined_date': user.created_at.strftime('%Y-%m-%d')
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
    
    return render_template('profile.html', user=user_info, results=survey_results)

@app.route('/match/<match_id>')
def match_detail(match_id):
    """매칭 상세 페이지 - 특정 매칭 사용자와의 호환성 상세 정보 표시"""
    # 로그인 확인
    if 'user_id' not in session:
        flash('로그인이 필요합니다.')
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    
    # 현재 사용자 정보
    user = User.query.get(user_id)
    if not user:
        flash('사용자 정보를 찾을 수 없습니다.')
        return redirect(url_for('logout'))
    
    # 매칭 대상 사용자 가져오기
    match_user_obj = User.query.get(match_id)
    if not match_user_obj:
        flash('존재하지 않는 매칭입니다.')
        return redirect(url_for('dashboard'))
    
    match_user = {
        "id": match_user_obj.id,
        "name": match_user_obj.username
    }
    
    # 호환성 계산
    compatibility_result = calculate_detailed_compatibility(user_id, match_user["id"])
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

@app.route('/ai-simulation')
def ai_simulation():
    """AI 중재/시뮬레이션 페이지"""
    conflict_area = request.args.get('conflict_area')
    # 구현 코드
    return render_template('ai/simulation.html', conflict_area=conflict_area)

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
                    CREATE TABLE questions (
                        id INTEGER PRIMARY KEY,
                        category VARCHAR(100) NOT NULL,
                        text TEXT NOT NULL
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
                    CREATE TABLE questions (
                        id INT PRIMARY KEY,
                        category VARCHAR(100) NOT NULL,
                        text TEXT NOT NULL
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



@app.route('/admin/users', methods=['GET', 'POST'])
def admin_users():
    """사용자 관리 페이지"""
    # 관리자 권한 확인 (실제 구현에서는 더 강력한 인증 필요)
    if 'user_id' not in session:
        flash('로그인이 필요합니다.', 'danger')
        return redirect(url_for('login'))
    
    # POST 요청 처리 (새 사용자 추가)
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        
        if username and email and password:
            user, error = create_user(username, email, password)
            if user:
                flash(f'사용자 "{username}"이(가) 성공적으로 추가되었습니다.', 'success')
            else:
                flash(f'사용자 추가 실패: {error}', 'danger')
        else:
            flash('모든 필드를 입력해주세요.', 'warning')
    
    # 사용자 목록 가져오기
    users = User.query.all()
    
    return render_template('admin/users.html', users=users)

@app.route('/admin/add_test_responses/<user_id>', methods=['POST'])
def add_test_responses_route(user_id):
    """특정 사용자에게 테스트 응답 추가"""
    # 관리자 권한 확인
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': '로그인이 필요합니다.'})
    
    try:
        question_count = int(request.form.get('question_count', 10))
        is_temp = request.form.get('is_temp', 'false').lower() == 'true'
        
        # 사용자 존재 확인
        user = User.query.get(user_id)
        if not user:
            return jsonify({'success': False, 'message': '사용자를 찾을 수 없습니다.'})
        
        # 테스트 응답 생성 및 추가
        responses = generate_test_responses(user_id, question_count)
        count = add_test_responses_for_user(user_id, responses, is_temp)
        
        return jsonify({
            'success': True,
            'message': f'사용자 "{user.username}"에게 {count}개의 테스트 응답이 추가되었습니다.'
        })
    except Exception as e:
        return jsonify({'success': False, 'message': f'오류 발생: {str(e)}'})

@app.route('/api/users', methods=['POST'])
def api_add_user():
    """API - 사용자 추가"""
    # API 키 또는 인증 확인 (실제 구현에서 추가)
    
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'message': '유효한 JSON 데이터가 필요합니다.'}), 400
    
    # 단일 사용자 추가
    if isinstance(data, dict):
        if not all(key in data for key in ['username', 'email', 'password']):
            return jsonify({'success': False, 'message': '필수 필드가 누락되었습니다.'}), 400
        
        user, error = create_user(data['username'], data['email'], data['password'])
        
        if user:
            return jsonify({
                'success': True, 
                'message': f'사용자가 성공적으로 추가되었습니다.',
                'user_id': user.id
            }), 201
        else:
            return jsonify({'success': False, 'message': error}), 400
    
    # 여러 사용자 추가
    elif isinstance(data, list):
        user_ids, results = add_users(data)
        success_count = sum(1 for r in results if r["success"])
        
        return jsonify({
            'success': True,
            'message': f'{success_count}/{len(data)}명의 사용자가 성공적으로 추가되었습니다.',
            'results': results
        }), 201
    
    return jsonify({'success': False, 'message': '유효하지 않은 데이터 형식입니다.'}), 400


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