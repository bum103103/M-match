from models import Question, SurveyResponse, User
import numpy as np
from collections import defaultdict

# 카테고리별 question_id 범위 정의
CATEGORY_QUESTION_RANGES = {
    1: range(1, 51),     # 1~50
    2: range(51, 101),   # 51~100
    3: range(101, 151),  # 101~150
    4: range(151, 201),  # 151~200
    5: range(201, 251),  # 201~250
    6: range(251, 301),  # 251~300
    7: range(301, 351),  # 301~350
    8: range(351, 401),  # 351~400
}

CATEGORY_LABELS = {
    1: '재정 관리와 가치관',
    2: '가사 분담과 집안일 스타일',
    3: '의사소통과 갈등 해결 방식',
    4: '미래 계획과 목표 설정',
    5: '가족 관계와 사회적 교류',
    6: '자녀 양육 철학과 교육관',
    7: '개인 공간과 취미 활동',
    8: '스트레스 관리와 정서적 지원',
}

# 카테고리별 가중치 정의 (기본값 1)
CATEGORY_WEIGHTS = {
    '재정 관리와 가치관': 1,
    '가사 분담과 집안일 스타일': 1,
    '의사소통과 갈등 해결 방식': 1,
    '미래 계획과 목표 설정': 1,
    '가족 관계와 사회적 교류': 1,
    '자녀 양육 철학과 교육관': 1,
    '개인 공간과 취미 활동': 1,
    '스트레스 관리와 정서적 지원': 1,
}

def get_question_categories():
    """설문 질문 카테고리 매핑 로드"""
    questions = Question.query.all()
    return {str(q.id): q.category for q in questions}

def get_user_responses(user_id):
    """사용자의 설문 응답 조회 (question_id: answer)"""
    responses = SurveyResponse.query.filter_by(user_id=user_id).all()
    return {str(r.question_id): int(r.answer) for r in responses}

def get_score_by_distance(distance):
    # 거리별 점수 변환: 0차이=2점, 1차이=1점, 2차이=0.6점, 3차이=0.2점, 4이상=0점
    if distance == 0:
        return 2.0
    elif distance == 1:
        return 1.0
    elif distance == 2:
        return 0.6
    elif distance == 3:
        return 0.2
    else:
        return 0

def calculate_category_scores(user1_id, user2_id):
    """
    두 사용자의 설문 응답을 비교하여,
    8개 카테고리별 점수(0~100)를 반환합니다.
    """
    user1_responses = get_user_responses(user1_id)
    user2_responses = get_user_responses(user2_id)
    category_scores = {i: 0 for i in range(1, 9)}
    category_counts = {i: 0 for i in range(1, 9)}
    for cat_num, q_range in CATEGORY_QUESTION_RANGES.items():
        for qid in q_range:
            qid_str = str(qid)
            if qid_str in user1_responses and qid_str in user2_responses:
                distance = abs(user1_responses[qid_str] - user2_responses[qid_str])
                score = get_score_by_distance(distance)
                category_scores[cat_num] += score
                category_counts[cat_num] += 1
    # 100점 만점으로 변환
    for cat_num in category_scores:
        if category_counts[cat_num]:
            category_scores[cat_num] = (category_scores[cat_num] / (category_counts[cat_num] * 2)) * 100
        else:
            category_scores[cat_num] = None  # 응답이 없으면 None
    # 카테고리명과 함께 반환
    return {CATEGORY_LABELS[cat_num]: category_scores[cat_num] for cat_num in category_scores}

def calculate_detailed_compatibility(user1_id, user2_id):
    """두 사용자의 응답 호환성을 카테고리별로 상세하게 계산 (우선순위 카테고리 가중치 2배)"""
    user1_responses = get_user_responses(user1_id)
    user2_responses = get_user_responses(user2_id)
    
    if not user1_responses or not user2_responses:
        return {
            "overall": 0,
            "categories": {},
            "potential_conflicts": []
        }
    
    # 공통 질문 ID 찾기
    common_questions = set(user1_responses.keys()) & set(user2_responses.keys())
    
    if not common_questions:
        return {
            "overall": 0,
            "categories": {},
            "potential_conflicts": []
        }
    
    # 질문 카테고리 정보 로드
    question_categories = get_question_categories()
    
    # 사용자 우선순위 카테고리 가져오기
    user1_obj = User.query.get(user1_id)
    user2_obj = User.query.get(user2_id)
    user1_priority = user1_obj.priority_category if user1_obj else None
    user2_priority = user2_obj.priority_category if user2_obj else None
    
    # 카테고리별 계산을 위한 초기화
    category_scores = defaultdict(lambda: {"total_diff": 0, "count": 0})
    
    # 응답 차이 계산
    total_diff = 0
    total_weighted_diff = 0
    total_weight = 0
    
    for q_id in common_questions:
        if q_id not in question_categories:
            continue
        user1_answer = int(user1_responses[q_id])
        user2_answer = int(user2_responses[q_id])
        diff = abs(user1_answer - user2_answer)
        category = question_categories[q_id]
        weight = CATEGORY_WEIGHTS.get(category, 1)
        # 우선순위 카테고리면 가중치 2배
        if category == user1_priority or category == user2_priority:
            weight *= 2
        category_scores[category]["total_diff"] += diff
        category_scores[category]["count"] += 1
        total_diff += diff
        total_weighted_diff += diff * weight
        total_weight += weight
    
    # 카테고리별 호환성 계산
    category_compatibility = {}
    for category, data in category_scores.items():
        if data["count"] > 0:
            max_category_diff = data["count"] * 4  # 각 질문당 최대 차이 4
            category_compatibility[category] = (1 - (data["total_diff"] / max_category_diff)) * 100
    
    # 전체 호환성 계산 (가중치 적용)
    if total_weight > 0:
        overall_compatibility = (1 - (total_weighted_diff / (total_weight * 4))) * 100
    else:
        overall_compatibility = 0
    
    # 잠재적 갈등 영역 식별 (호환성이 낮은 카테고리)
    potential_conflicts = []
    for category, score in category_compatibility.items():
        if score < 70:  # 70% 미만 호환성은 잠재적 갈등으로 간주
            potential_conflicts.append({
                "area": category,
                "score": score,
                "message": generate_conflict_message(category, score)
            })
    
    return {
        "overall": round(overall_compatibility, 1),
        "categories": {k: round(v, 1) for k, v in category_compatibility.items()},
        "potential_conflicts": sorted(potential_conflicts, key=lambda x: x["score"])
    }

def generate_conflict_message(category, score):
    """카테고리와 점수에 따른 갈등 메시지 생성"""
    messages = {
        "재정 관리와 가치관": [
            "재정 관리 방식에 차이가 있습니다. 주 1회 재정 회의를 가져보세요.",
            "돈을 관리하는 방식과 가치관에 차이가 있습니다. 공동 예산 계획을 세워보세요."
        ],
        "가사 분담과 집안일 스타일": [
            "가사 분담 관련 차이가 큽니다. 분담표를 만들어 보세요.",
            "집안일 스타일에 차이가 있습니다. 서로의 기대치를 명확히 이야기해보세요."
        ],
        "의사소통과 갈등 해결 방식": [
            "의사소통 방식에 차이가 있습니다. 정기적인 대화 시간을 가져보세요.",
            "갈등 해결 방식에 차이가 있습니다. '나' 메시지를 사용하는 연습을 해보세요."
        ],
        "미래 계획과 목표 설정": [
            "미래 계획에 대한 관점이 다릅니다. 5년/10년 계획을 함께 세워보세요.",
            "목표 설정 방식에 차이가 있습니다. 단기 및 장기 목표 리스트를 공유해보세요."
        ],
        "가족 관계와 사회적 교류": [
            "가족 관계에 대한 기대가 다릅니다. 방문 빈도와 방식에 대해 논의해보세요.",
            "사회적 활동 수준에 차이가 있습니다. 독립적 활동과 공동 활동의 균형을 찾아보세요."
        ],
        "자녀 양육 철학과 교육관": [
            "자녀 양육 방식에 차이가 있습니다. 핵심 가치와 원칙에 대해 대화해보세요.",
            "교육관에 차이가 있습니다. 서로의 경험과 기대에 대해 이야기해보세요."
        ],
        "개인 공간과 취미 활동": [
            "개인 시간과 공간에 대한 요구가 다릅니다. 주간 일정표를 함께 계획해보세요.",
            "취미와 여가 활동 선호도가 다릅니다. 공통 활동과 개인 활동의 균형점을 찾아보세요."
        ],
        "스트레스 관리와 정서적 지원": [
            "스트레스 대처 방식에 차이가 있습니다. 서로의 스트레스 신호를 인식하는 법을 배워보세요.",
            "정서적 지원 방식에 차이가 있습니다. 서로가 원하는 지원 방식에 대해 이야기해보세요."
        ]
    }
    
    # 카테고리에 해당하는 메시지가 없으면 기본 메시지 사용
    if category not in messages:
        return f"{category} 영역에서 차이가 있습니다. 이 부분에 대해 더 깊은 대화를 나눠보세요."
    
    # 점수에 따라 메시지 선택 (점수가 낮을수록 더 심각한 메시지)
    index = 0 if score < 50 else 1
    return messages[category][index]

def get_compatibility_recommendations(compatibility_result):
    """호환성 결과에 따른 맞춤형 권장사항 생성"""
    overall_score = compatibility_result["overall"]
    categories = compatibility_result["categories"]
    conflicts = compatibility_result["potential_conflicts"]
    
    recommendations = []
    
    # 전체 호환성 점수에 따른 기본 권장사항
    if overall_score >= 90:
        recommendations.append({
            "type": "overall",
            "title": "높은 호환성",
            "message": "전반적으로 매우 높은 호환성을 보입니다. 서로의 가치관과 생활방식이 잘 맞는 것으로 보입니다."
        })
    elif overall_score >= 75:
        recommendations.append({
            "type": "overall",
            "title": "양호한 호환성",
            "message": "전반적으로 양호한 호환성을 보입니다. 몇 가지 영역에서 차이가 있지만, 충분히 조율 가능합니다."
        })
    elif overall_score >= 60:
        recommendations.append({
            "type": "overall",
            "title": "중간 수준의 호환성",
            "message": "중간 수준의 호환성을 보입니다. 일부 중요 영역에서 차이가 있으니, 이에 대한 깊은 대화가 필요합니다."
        })
    else:
        recommendations.append({
            "type": "overall",
            "title": "낮은 호환성",
            "message": "주요 영역에서 상당한 차이를 보입니다. 핵심 가치관과 생활방식 차이에 대해 충분한 논의가 필요합니다."
        })
    
    # 가장 호환성이 높은 영역 3개 추출
    if categories:
        top_categories = sorted(categories.items(), key=lambda x: x[1], reverse=True)[:3]
        recommendations.append({
            "type": "strengths",
            "title": "강점 영역",
            "message": f"다음 영역에서 특히 높은 호환성을 보입니다: {', '.join([f'{cat} ({score:.1f}%)' for cat, score in top_categories])}"
        })
    
    # 갈등 영역별 권장사항
    if conflicts:
        for conflict in conflicts[:3]:  # 상위 3개 갈등 영역에 대해서만
            recommendations.append({
                "type": "conflict",
                "title": f"갈등 가능성: {conflict['area']}",
                "message": conflict["message"]
            })
    
    return recommendations

def get_visualization_data(compatibility_result):
    """호환성 결과를 시각화할 수 있는 데이터 형식으로 변환"""
    categories = compatibility_result["categories"]
    
    # 레이더 차트용 데이터
    radar_data = []
    for category, score in categories.items():
        radar_data.append({
            "category": category,
            "score": score
        })
    
    # 막대 그래프용 데이터
    bar_data = []
    for category, score in sorted(categories.items(), key=lambda x: x[1], reverse=True):
        bar_data.append({
            "category": category,
            "score": score,
            "color": get_color_for_score(score)
        })
    
    return {
        "radar": radar_data,
        "bar": bar_data,
        "overall": compatibility_result["overall"]
    }

def get_color_for_score(score):
    """점수에 따른 색상 코드 반환"""
    if score >= 90:
        return "#28a745"  # 녹색 (매우 좋음)
    elif score >= 75:
        return "#5cb85c"  # 연한 녹색 (좋음)
    elif score >= 60:
        return "#ffc107"  # 노란색 (보통)
    elif score >= 40:
        return "#f0ad4e"  # 주황색 (주의)
    else:
        return "#dc3545"  # 빨간색 (매우 낮음)