class SheetError(Exception):
    pass


class CycleError(SheetError):
    pass


class UndefinedCell(SheetError):
    pass
