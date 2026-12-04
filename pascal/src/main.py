
import json
import sys

from .pascal.errors import PascalError
from .pascal.interpreter import Interpreter
from .pascal.parser import Parser


def main() -> int: # pragma: no cover
    if len(sys.argv) != 2:
        print('usage: python -m src.main path/to/program.pas', file=sys.stderr)
        return 1
    path = sys.argv[1]
    try:
        with open(path, 'r', encoding='utf-8') as f:
            text = f.read()
    except Exception as e:
        print(f'{path}: error: {e}', file=sys.stderr)
        return 1

    try:
        program = Parser(text).parse()
        scope = Interpreter().visit(program)
        print(json.dumps(scope.scopes[0], sort_keys=True, ensure_ascii=False))
        return 0
    except PascalError as e:
        print(f'{path}:{e.line}:{e.col}: {e.category}: {e.message}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
