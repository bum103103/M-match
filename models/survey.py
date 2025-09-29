class SurveyResponse:
    def __init__(self, response_id, user_id, responses, timestamp=None):
        self.response_id = response_id
        self.user_id = user_id
        self.responses = responses  # 설문 응답 딕셔너리
        self.timestamp = timestamp

    def __repr__(self):
        return f"SurveyResponse(response_id='{self.response_id}', user_id='{self.user_id}', timestamp='{self.timestamp}')"