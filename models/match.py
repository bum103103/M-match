class Match:
    def __init__(self, match_id, user1_id, user2_id, compatibility_score, details=None):
        self.match_id = match_id
        self.user1_id = user1_id
        self.user2_id = user2_id
        self.compatibility_score = compatibility_score
        self.details = details  # 매칭 상세 정보 (선택 사항)

    def __repr__(self):
        return f"Match(match_id='{self.match_id}', user1_id='{self.user1_id}', user2_id='{self.user2_id}', compatibility_score={self.compatibility_score})"