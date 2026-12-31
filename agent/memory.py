class AgentMemory:

    def __init__(self):
        self.memories = []

    def remember(self, information):
        self.memories.append(information)

    def recall(self):
        return self.memories

    def clear(self):
        self.memories.clear()