class MeridianTools:

    def __init__(self):
        self.available_tools = []

    def get_tools(self):
        return self.available_tools

    def register_tool(self, tool):
        self.available_tools.append(tool)