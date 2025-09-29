class User:
    def __init__(self, user_id, username, email, password, created_at=None):
        self.user_id = user_id
        self.username = username
        self.email = email
        self.password = password  # 해싱된 비밀번호 저장
        self.created_at = created_at

    def __repr__(self):
        return f"User(user_id='{self.user_id}', username='{self.username}', email='{self.email}')"