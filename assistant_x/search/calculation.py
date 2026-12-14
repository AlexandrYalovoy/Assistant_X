# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Small arithmetic checks. Never execute source expressions, macros, or model code.

Only evaluate directly stated, single-line formula and input definitions on one
page or in a supplied question. A match certifies arithmetic alone.
"""

from fractions import Fraction
import re

NUMBER = r"[0-9]{1,20}(?:[.,][0-9]{1,16})?"
NAME = r"[A-Za-z][A-Za-z0-9_]{0,15}"
EXPONENT = re.compile(r"(?:\^[+-]?[1-9]|⁻?[¹²³⁴⁵⁶⁷⁸⁹])")
TOKEN = re.compile(rf"{NUMBER}|{NAME}|{EXPONENT.pattern}|[-+*/()]")
POWER = str.maketrans("⁻¹²³⁴⁵⁶⁷⁸⁹", "-123456789")
INPUT = re.compile(rf"([+-]?{NUMBER})(?: ([^\s=]{{1,24}}))?")
REFERENCE = re.compile(r"\s*\[[A-Z]-\d{5}(?:-\d{2})?,[^\[\]\n]*\bPDF\s+\d+\]\s*\.?\s*$")


def _number(value):
    if not re.fullmatch(rf"[+-]?{NUMBER}", value):
        raise ValueError
    return Fraction(value.replace(",", "."))


def _compute(expr, values):
    """Recursive descent, with explicit precedence and a bounded token count."""
    if len(expr) > 256:
        raise ValueError
    expr = expr.replace("·", "*").replace("×", "*").replace("−", "-")
    tokens = TOKEN.findall(expr)
    if len(tokens) > 64 or "".join(tokens) != "".join(expr.split()):
        raise ValueError
    used = set()
    pos = 0

    def peek():
        return tokens[pos] if pos < len(tokens) else ""

    def take():
        nonlocal pos
        atom = peek()
        pos += 1
        return atom

    def term():
        atom = take()
        if atom == "(":
            result = add()
            if take() != ")":
                raise ValueError
            return result
        if atom in ("+", "-"):
            a, u = term()
            return (-a if atom == "-" else a), u
        if atom in values:
            used.add(atom)
            value, unit = values[atom]
        else:
            value, unit = _number(atom), ""
        # Never exponentiate a compound expression, a dimensioned quantity or another power.
        if EXPONENT.fullmatch(peek()):
            if unit:
                raise ValueError
            exponent = int(take().removeprefix("^").translate(POWER))
            value = value**exponent
        return value, unit

    def multiply():
        a, u = term()
        while peek() in ("*", "/"):
            op = take()
            b, v = term()
            if op == "*":
                if u and v:
                    raise ValueError
                a, u = a * b, u or v
            else:
                if v and u != v:
                    raise ValueError
                a, u = a / b, "" if v else u
        return a, u

    def add():
        a, u = multiply()
        while peek() in ("+", "-"):
            op = take()
            b, v = multiply()
            if u != v:
                raise ValueError
            a = a + b if op == "+" else a - b
        return a, u

    result = add()
    if pos != len(tokens) or used != set(values):
        raise ValueError
    return result


def equation(line):
    """A bare arithmetic equality needs no interpretation of engineering variables."""
    line = line.strip().rstrip(".").replace("−", "-").replace("×", "*")
    if len(line) > 256 or not re.fullmatch(r"[-+0-9.,*/() \t]+=[-+0-9., \t]+", line):
        return None
    expr, claimed = line.split("=")
    try:
        actual, _ = _compute(expr, {})
        matches = actual == _number(claimed.strip())
    except (ValueError, ZeroDivisionError):
        return {"status": "unsupported"}
    return {"status": "arithmetic_match" if matches else "arithmetic_mismatch", "exact": str(actual)}


def _defined(lines, symbol, rhs):
    """One unambiguous standalone definition. Do not join cells across rows."""
    pattern = re.compile(rf"^{re.escape(symbol)}\s*=\s*(.*)$")
    return [m[1] for line in lines if (m := pattern.fullmatch(line.strip()))] == [rhs]


def check(lib, answer, data):
    try:
        expression, symbol, inputs = data["expression"], data["symbol"], data["inputs"]
        if (
            not re.fullmatch(NAME, symbol)
            or len(expression) > 256
            or not isinstance(inputs, dict)
            or not 1 <= len(inputs) <= 16
        ):
            raise ValueError
        if data.get("code") is None and data.get("page") is None:
            body = data.get("question", "")
            if len(body) > 16000:
                raise ValueError
            basis = "supplied_question"
        else:
            code, page = data["code"], data["page"]
            if not re.fullmatch(r"[A-Z]-\d{5}(?:-\d{2})?", code) or type(page) is not int or not 1 <= page <= 9999999:
                raise ValueError
            body = lib.page_text(code, page)
            basis = "page_text"
        if not body:
            return {"status": "missing_source"}
        lines = body.splitlines()
        if not _defined(lines, symbol, expression):
            return {"status": "formula_unconfirmed"}
        values = {}
        for name, raw in inputs.items():
            if name == symbol or not re.fullmatch(NAME, name) or not (match := INPUT.fullmatch(raw)):
                raise ValueError
            if not _defined(lines, name, raw):
                return {"status": "input_unconfirmed", "symbol": name}
            values[name] = _number(match[1]), match[2] or ""
        actual, unit = _compute(expression, values)
        if unit != data.get("unit", ""):
            return {"status": "unit_mismatch", "unit": unit}
        claim = data["result"]
        if actual != _number(claim):
            return {"status": "arithmetic_mismatch", "exact": str(actual), "unit": unit}
        output = [REFERENCE.sub("", line) for line in answer.splitlines()]
        if not _defined(output, symbol, f"{claim} {unit}".rstrip()):
            return {"status": "answer_mismatch"}
        return {"status": "arithmetic_match", "basis": basis, "exact": str(actual), "unit": unit}
    except (ValueError, KeyError, TypeError, AttributeError, ZeroDivisionError):
        return {"status": "unsupported"}
