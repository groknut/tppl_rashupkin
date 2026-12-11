
from dataclasses import dataclass


@dataclass
class Number:
    value: int | float
    line: int
    col: int


@dataclass
class Var:
    name: str
    line: int
    col: int


@dataclass
class UnaryOp:
    op: str
    operand: 'Node'
    line: int
    col: int


@dataclass
class BinOp:
    op: str
    left: 'Node'
    right: 'Node'
    line: int
    col: int


@dataclass
class Assign:
    name: str
    expr: 'Node'
    line: int
    col: int


@dataclass
class Empty:
    pass


@dataclass
class Block:
    statements: list

@dataclass
class Program:
    block: Block

@dataclass
class Print:
    expr: 'Node'
    line: int
    col: int

Node = Number | Var | UnaryOp | BinOp | Assign | Empty | Block | Program | Print
