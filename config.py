# 설정 및 상수 정의
import os
from dotenv import load_dotenv

# .env 파일에서 환경 변수 로드 (있는 경우)
load_dotenv()

# 애플리케이션 설정
APP_NAME = "The Marriage Match"
APP_VERSION = "1.0.0"

# 보안 키 설정 - 환경 변수 또는 기본값 사용
# 실제 배포 시 환경 변수로 반드시 설정해야 함
SECRET_KEY = os.environ.get('SECRET_KEY', 'dev_temporary_key')

# 환경 설정
FLASK_ENV = os.environ.get('FLASK_ENV', 'development')
DEBUG = FLASK_ENV == 'development'

# 파일 경로 설정
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')

# 데이터베이스 설정
# MySQL (기본값)
DB_USER = os.environ.get('DB_USER', 'root')
DB_PASSWORD = os.environ.get('DB_PASSWORD', '1234')  # 기본 비밀번호로 1234 설정
DB_HOST = os.environ.get('DB_HOST', 'localhost')
DB_NAME = os.environ.get('DB_NAME', 'marriage_match')
DB_PORT = os.environ.get('DB_PORT', '3306')  # MySQL 기본 포트

# SQLite (대체 옵션)
SQLITE_DB_PATH = os.path.join(DATA_DIR, 'database.db')
SQLITE_URI = f'sqlite:///{SQLITE_DB_PATH}'

# 기본적으로 MySQL 사용, 환경 변수로 SQLite 사용 가능
DB_TYPE = os.environ.get('DB_TYPE', 'mysql+pymysql')
if DB_TYPE.startswith('sqlite'):
    SQLALCHEMY_DATABASE_URI = SQLITE_URI
else:
    SQLALCHEMY_DATABASE_URI = f'{DB_TYPE}://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}'

SQLALCHEMY_TRACK_MODIFICATIONS = False

# 설문 관련 설정
# 라디오 버튼 옵션 (값, 표시텍스트)
RADIO_OPTIONS = [
    (1, "전혀 그렇지 않다"),
    (2, "그렇지 않은 편이다"),
    (3, "보통이다"),
    (4, "그런 편이다"),
    (5, "매우 그렇다")
]

# 설문 문항 샘플 - 실제 서비스에서는 더 많은 질문 추가 필요
SURVEY_QUESTIONS = [
    {"id": 1, "category": "재정 관리와 가치관", "text": "나는 월급이 들어오면 저축을 먼저 한다."},
    {"id": 2, "category": "재정 관리와 가치관", "text": "일정 금액 이상의 지출은 배우자와 상의해야 한다."},
    {"id": 3, "category": "가사 분담과 집안일 스타일", "text": "일상적인 집안일은 성별에 관계없이 공평하게 분담해야 한다."},
    {"id": 4, "category": "가사 분담과 집안일 스타일", "text": "집안일을 할 때 꼼꼼함보다 효율성을 더 중요시한다."},
    {"id": 5, "category": "의사소통과 갈등 해결 방식", "text": "갈등 상황에서 문제를 직접적으로 논의하고 해결하려고 한다."},
    {"id": 6, "category": "의사소통과 갈등 해결 방식", "text": "화가 났을 때 감정을 즉시 표현하기보다 진정한 후 대화한다."},
    {"id": 7, "category": "미래 계획과 목표 설정", "text": "나는 5년, 10년 후의 삶에 대한 구체적인 계획을 가지고 있다."},
    {"id": 8, "category": "미래 계획과 목표 설정", "text": "개인의 꿈을 위해 부부의 공동 목표를 일부 조정할 수 있다."},
    {"id": 9, "category": "가족 관계와 사회적 교류", "text": "배우자의 가족(시댁/처가)과 정기적으로 교류하는 것이 중요하다."},
    {"id": 10, "category": "가족 관계와 사회적 교류", "text": "명절이나 가족 행사에는 가능한 모든 행사에 참여해야 한다."},
    {"id": 11, "category": "새로운 카테고리", "text": "새로운 질문 내용입니다."}
]

# 보안 설정
SESSION_COOKIE_SECURE = FLASK_ENV == 'production'  # HTTPS에서만 쿠키 전송
SESSION_COOKIE_HTTPONLY = True  # JavaScript에서 쿠키 접근 불가
PERMANENT_SESSION_LIFETIME = 3600  # 세션 유효 시간 (초)
OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY')
