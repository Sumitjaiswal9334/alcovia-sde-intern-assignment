class ToolError(Exception):
    def __init__(self, code: str, message: str):
        self.code, self.message = code, message
        super().__init__(message)

def fail(code: str, message: str):
    raise ToolError(code, message)
