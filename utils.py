import os
import json
import uuid
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from models import Question, SurveyResponse, User, DealBreaker, db
def hash_password(password):
    """비밀번호 해싱"""
    return generate_password_hash(password)

def check_password(hashed_password, password):
    """비밀번호 확인"""
    return check_password_hash(hashed_password, password)

def load_questions():
    """설문 질문 로드"""
    try:
        # MySQL 데이터베이스에서 질문 가져오기
        questions = Question.query.order_by(Question.id).all()
        if not questions:
            print("경고: 데이터베이스에서 질문을 찾을 수 없습니다.")
            return []
        return questions
    except Exception as e:
        print(f"질문 로드 중 오류 발생: {str(e)}")
        return []

def save_survey_response(user_id, responses):
    """설문 응답 저장"""
    # 기존 응답 삭제 (같은 질문에 대한 중복 응답 방지)
    for q_id in responses:
        SurveyResponse.query.filter_by(user_id=user_id, question_id=int(q_id)).delete()
    
    # 새 응답 저장
    for q_id, answer in responses.items():
        if q_id != 'timestamp' and answer:  # timestamp 필드 제외
            response = SurveyResponse(
                user_id=user_id,
                question_id=int(q_id),
                answer=int(answer)
            )
            db.session.add(response)
    
    db.session.commit()

def get_user_responses(user_id):
    """사용자의 설문 응답 조회"""
    responses = SurveyResponse.query.filter_by(user_id=user_id, is_temp=False).all()
    return {str(r.question_id): r.answer for r in responses}

def calculate_compatibility(user1_id, user2_id):
    """두 사용자 간의 호환성 점수 계산"""
    # 각 사용자의 응답 가져오기
    user1_responses = get_user_responses(user1_id)
    user2_responses = get_user_responses(user2_id)
    
    # 사용자 1의 우선순위 카테고리 가져오기
    user1 = db.session.get(User, user1_id)
    priority_category = user1.priority_category if user1 else None
    
    # 카테고리별 점수 계산
    category_scores = {}
    total_score = 0
    total_questions = 0
    
    # 모든 질문 가져오기
    questions = Question.query.all()
    
    for question in questions:
        q_id = str(question.id)
        if q_id in user1_responses and q_id in user2_responses:
            # 응답 차이 계산 (1-5 스케일)
            diff = abs(int(user1_responses[q_id]) - int(user2_responses[q_id]))
            
            # 새로운 점수 계산 방식 (0-10 스케일)
            if diff == 0:  # 완전 일치
                score = 10
            elif diff == 1:  # 1칸 차이
                score = 7
            elif diff == 2:  # 2칸 차이
                score = 4
            else:  # 3칸 이상 차이
                score = 0
            
            # 우선순위 카테고리인 경우 점수 1.5배 (최대 10점)
            if question.category == priority_category:
                score = min(10, score * 1.5)
            
            # 카테고리별 점수 누적
            if question.category not in category_scores:
                category_scores[question.category] = {'total': 0, 'count': 0}
            category_scores[question.category]['total'] += score
            category_scores[question.category]['count'] += 1
            
            total_score += score
            total_questions += 1
    
    # 카테고리별 평균 점수 계산 (0-10 스케일)
    for category in category_scores:
        if category_scores[category]['count'] > 0:
            category_scores[category]['average'] = category_scores[category]['total'] / category_scores[category]['count']
    
    # 전체 평균 점수 계산 (0-10 스케일)
    final_score = (total_score / total_questions) if total_questions > 0 else 0
    
    # 0-10 스케일을 0-100% 스케일로 변환
    final_score_percentage = (final_score / 10) * 100
    
    return {
        'overall': round(final_score_percentage, 1),
        'categories': category_scores
    }

def get_deal_breakers(user_id):
    """사용자의 필수 조건 불러오기 (데이터베이스 버전)"""
    deal_breakers = {}
    db_deal_breakers = DealBreaker.query.filter_by(user_id=user_id).all()
    
    for db_record in db_deal_breakers:
        q_id = str(db_record.question_id)
        acceptable_answers = json.loads(db_record.acceptable_answers)
        
        deal_breakers[q_id] = {
            'acceptable_answers': acceptable_answers,
            'reason': db_record.reason
        }
    
    return deal_breakers

def save_deal_breakers(user_id, deal_breakers):
    """사용자의 필수 조건 저장 (데이터베이스 버전)"""
    # 기존 필수 조건 삭제
    DealBreaker.query.filter_by(user_id=user_id).delete()
    
    # 새 필수 조건 추가
    for q_id, condition in deal_breakers.items():
        acceptable_answers_json = json.dumps(condition.get('acceptable_answers', []))
        
        deal_breaker = DealBreaker(
            user_id=user_id,
            question_id=int(q_id),
            acceptable_answers=acceptable_answers_json,
            reason=condition.get('reason', '')
        )
        db.session.add(deal_breaker)
    
    db.session.commit()
    return True

def check_deal_breakers(user_id, other_id):
    """두 사용자 간 필수 조건 검사"""
    # 사용자의 필수 조건 가져오기
    user_deal_breakers = get_deal_breakers(user_id)
    
    # 상대방의 응답 가져오기
    other_responses = get_user_responses(other_id)
    
    # 필수 조건이 없거나 상대방 응답이 없으면 호환 가능
    if not user_deal_breakers or not other_responses:
        return True, ""
    
    # 각 필수 조건 검사
    for q_id, condition in user_deal_breakers.items():
        # 상대방의 응답 확인
        other_answer = other_responses.get(q_id)
        
        # 상대방이 이 질문에 응답하지 않았으면 넘어감
        if not other_answer:
            continue
        
        # 허용 가능한 응답 목록 가져오기
        acceptable_answers = condition.get('acceptable_answers', [])
        
        # 상대방의 응답이 허용 가능한 응답에 없으면 비호환
        if other_answer not in acceptable_answers:
            # 불일치 이유 생성
            question_text = "이 조건"  # 실제로는 질문 텍스트를 가져와야 함
            for q in load_questions():
                if str(q.id) == q_id:
                    question_text = q.text
                    break
            
            reason = f"{question_text}에 대한 응답이 필수 조건과 맞지 않습니다."
            if condition.get('reason'):
                reason += f" 이유: {condition['reason']}"
                
            return False, reason
    
    # 모든 필수 조건을 통과하면 호환 가능
    return True, ""


def save_temp_survey_response(user_id, responses):
    """설문 응답 임시 저장"""
    for q_id, answer in responses.items():
        if q_id.isdigit() and answer:  # 질문 ID와 응답이 유효한지 확인
            # 기존 임시 응답 찾기
            existing_response = SurveyResponse.query.filter_by(
                user_id=user_id, 
                question_id=int(q_id)
            ).first()
            
            if existing_response:
                # 기존 응답 업데이트
                existing_response.answer = int(answer)
                existing_response.is_temp = True
                existing_response.updated_at = datetime.utcnow()
            else:
                # 새 응답 추가
                response = SurveyResponse(
                    user_id=user_id,
                    question_id=int(q_id),
                    answer=int(answer),
                    is_temp=True
                )
                db.session.add(response)
    
    db.session.commit()
    return True

def get_temp_user_responses(user_id):
    """사용자의 임시 설문 응답 조회"""
    responses = SurveyResponse.query.filter_by(user_id=user_id, is_temp=True).all()
    return {str(r.question_id): r.answer for r in responses}

def finalize_responses(user_id, question_ids=None):
    """임시 응답을 최종 응답으로 변환"""
    query = SurveyResponse.query.filter_by(user_id=user_id, is_temp=True)
    
    # 특정 질문 ID들만 최종화하는 경우
    if question_ids:
        query = query.filter(SurveyResponse.question_id.in_(question_ids))
    
    responses = query.all()
    for response in responses:
        response.is_temp = False
    
    db.session.commit()
    return True


def create_user(username, email, password):
    """새로운 사용자 동적 생성"""
    # 중복 사용자 확인
    existing_user = User.query.filter_by(username=username).first()
    if existing_user:
        return None, "이미 존재하는 아이디입니다."
    
    # 이메일 중복 확인
    existing_email = User.query.filter_by(email=email).first()
    if existing_email:
        return None, "이미 사용 중인 이메일입니다."
    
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

def add_users(user_data_list):
    """사용자 리스트를 동적으로 추가"""
    user_ids = {}
    results = []
    
    for user_data in user_data_list:
        if not all(key in user_data for key in ["username", "email", "password"]):
            results.append({
                "success": False,
                "username": user_data.get("username", "Unknown"),
                "error": "필수 필드(username, email, password)가 누락되었습니다."
            })
            continue
            
        new_user, error = create_user(
            user_data["username"],
            user_data["email"],
            user_data["password"]
        )
        
        if new_user:
            user_ids[user_data["username"]] = new_user.id
            results.append({
                "success": True,
                "username": new_user.username,
                "id": new_user.id
            })
        else:
            results.append({
                "success": False,
                "username": user_data["username"],
                "error": error
            })
    
    return user_ids, results

def generate_test_responses(user_id, question_count=10, seed=None):
    """특정 사용자를 위한 테스트 응답 생성"""
    import random
    if seed is not None:
        random.seed(seed)  # 재현 가능한 결과를 위한 시드 설정
    
    # 사용 가능한 총 질문 수 확인
    total_questions = Question.query.count()
    if total_questions == 0:
        return []
    
    # 응답 생성
    responses = []
    for i in range(1, min(question_count + 1, total_questions + 1)):
        responses.append({
            "question_id": i,
            "answer": random.randint(1, 5)  # 1-5 사이의 무작위 응답
        })
    
    return responses

def add_test_responses_for_user(user_id, responses, is_temp=False):
    """사용자에게 테스트 응답 추가"""
    added_count = 0
    for resp in responses:
        # 기존 응답 확인
        existing_response = SurveyResponse.query.filter_by(
            user_id=user_id, 
            question_id=resp["question_id"]
        ).first()
        
        if existing_response:
            # 기존 응답 업데이트
            existing_response.answer = resp["answer"]
            existing_response.is_temp = is_temp
        else:
            # 새 응답 추가
            response = SurveyResponse(
                user_id=user_id,
                question_id=resp["question_id"],
                answer=resp["answer"],
                is_temp=is_temp
            )
            db.session.add(response)
            added_count += 1
    
    db.session.commit()
    return added_count