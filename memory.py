class Memory:
    def __init__(self):
        self.conversations = {}

    def get_history(self, user_id):
        return self.conversations.get(user_id, [])

    def add_message(self, user_id, role, content):
        if user_id not in self.conversations:
            self.conversations[user_id] = []
        self.conversations[user_id].append({"role": role, "content": content})
        # Keep history limited to prevent extensive token usage, e.g., last 10 messages
        if len(self.conversations[user_id]) > 10:
             self.conversations[user_id] = self.conversations[user_id][-10:]

session_memory = Memory()
