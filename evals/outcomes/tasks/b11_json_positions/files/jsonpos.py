class JSONParseError(ValueError):
    def __init__(self, message, offset, line, column):
        super().__init__("%s at line %d column %d" % (message, line, column))
        self.message = message
        self.offset = offset
        self.line = line
        self.column = column


def parse(text):
    raise NotImplementedError
