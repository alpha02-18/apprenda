"""Safe AST-whitelisted SymPy engine (zero eval / sympify execution risk)."""
import ast
import json
import subprocess
import sys
import threading
from functools import lru_cache

import sympy as sp

X = sp.Symbol("x", real=True)
Z = sp.Symbol("x")

TIMEOUT = 8
MAX_DISPLAY = 1200
MAX_NESTED_POWER = 40
MAX_BITS = 256
_SLOTS = threading.BoundedSemaphore(2)

ALLOWED_FUNCS = {
    "sin": sp.sin,
    "cos": sp.cos,
    "tan": sp.tan,
    "exp": sp.exp,
    "log": sp.log,
    "ln": sp.log,
    "sqrt": sp.sqrt,
    "abs": sp.Abs,
}

ALLOWED_NAMES = {
    "x": X,
    "pi": sp.pi,
    "e": sp.E,
    "E": sp.E,
}

OPERATIONS = {
    "diff": "Dérivée (par rapport à x)",
    "integrate": "Primitive (par rapport à x)",
    "expand": "Développement",
    "factor": "Factorisation",
    "solve": "Résolution (expression = 0)",
}

FORBIDDEN_TOKENS = ("__", ";", "=", "[", "]", "{", "}", '"', "'", "\\", ".")


def _power_load(node):
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
        exponent = node.right.value if isinstance(node.right, ast.Constant) else 12
        size = abs(exponent) if isinstance(exponent, (int, float)) else 12
        return _power_load(node.left) * max(1, size)
    return max([_power_load(child) for child in ast.iter_child_nodes(node)], default=1)


def _translate(node, depth=0):
    if depth > 24:
        raise ValueError("Expression trop complexe.")

    if isinstance(node, ast.Expression):
        return _translate(node.body, depth + 1)

    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ValueError("Seuls les nombres réels sont autorisés.")
        if abs(node.value) > 10**6:
            raise ValueError("Nombre trop grand (limite : 1 000 000).")
        return sp.Rational(node.value) if isinstance(node.value, int) else sp.nsimplify(node.value, tolerance=1e-9)

    if isinstance(node, ast.Name):
        if node.id not in ALLOWED_NAMES:
            raise ValueError(f"Symbole non autorisé : « {node.id} ». Utilisez x, pi ou e.")
        return ALLOWED_NAMES[node.id]

    if isinstance(node, ast.UnaryOp):
        operand = _translate(node.operand, depth + 1)
        if isinstance(node.op, ast.UAdd):
            return operand
        if isinstance(node.op, ast.USub):
            return -operand
        raise ValueError("Opérateur unaire non autorisé.")

    if isinstance(node, ast.BinOp):
        left = _translate(node.left, depth + 1)
        right = _translate(node.right, depth + 1)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            if right == 0:
                raise ValueError("Division par zéro impossible.")
            return left / right
        if isinstance(node.op, ast.Pow):
            # Guard against exponential DoS such as 9**9**9.
            if not isinstance(right, sp.Number) or abs(float(right)) > 12:
                raise ValueError("Exposant limité à une constante comprise entre -12 et 12.")
            if isinstance(left, sp.Rational):
                if left == 0 and right < 0:
                    raise ValueError("Division par zéro impossible.")
                if max(abs(left.p), left.q).bit_length() * abs(float(right)) > MAX_BITS:
                    raise ValueError("Le nombre obtenu est trop grand.")
            return left**right
        raise ValueError("Opérateur binaire non autorisé.")

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in ALLOWED_FUNCS:
            raise ValueError("Fonction non autorisée. Fonctions permises : sin, cos, tan, exp, log, ln, sqrt, abs.")
        if node.keywords or len(node.args) != 1:
            raise ValueError(f"La fonction {node.func.id}() attend exactement un argument.")
        arg = _translate(node.args[0], depth + 1)
        return ALLOWED_FUNCS[node.func.id](arg)

    raise ValueError("Syntaxe non autorisée dans l'expression.")


def parse_expression(raw):
    text = (raw or "").strip()
    if not text:
        raise ValueError("Veuillez saisir une expression mathématique.")
    if len(text) > 80:
        raise ValueError("Expression trop longue (maximum 80 caractères).")
    for tok in FORBIDDEN_TOKENS:
        if tok in text:
            raise ValueError(f"Caractère ou motif interdit : « {tok} ».")
    cleaned = text.replace("^", "**")
    try:
        tree = ast.parse(cleaned, mode="eval")
    except SyntaxError:
        raise ValueError("Syntaxe invalide. Exemple : x**2 + 2*x + 1 ou x*exp(x).")
    except (ValueError, MemoryError, RecursionError):
        raise ValueError("Expression illisible. Vérifiez les caractères saisis.")
    if _power_load(tree) > MAX_NESTED_POWER:
        raise ValueError("Les puissances imbriquées sont trop grandes.")
    expr = _translate(tree)
    if expr.has(sp.zoo, sp.nan, sp.oo, -sp.oo):
        raise ValueError("Cette expression n'est pas définie.")
    return expr


def compute(expr_str, operation="diff"):
    if operation not in OPERATIONS:
        raise ValueError("Opération inconnue.")
    expr = parse_expression(expr_str)
    try:
        if operation == "diff":
            display = str(sp.simplify(sp.diff(expr, X)))
        elif operation == "integrate":
            res = sp.integrate(expr, X)
            if res.has(sp.Integral):
                raise ValueError("Aucune primitive simple n'a été trouvée pour cette expression.")
            display = f"{res} + C"
        elif operation == "expand":
            display = str(sp.expand(expr))
        elif operation == "factor":
            display = str(sp.factor(expr))
        elif expr == 0:
            display = "Tous les réels sont solutions"
        else:
            solutions = sp.solve(expr.subs(X, Z), Z)
            display = ", ".join(str(s) for s in solutions) if solutions else "Aucune solution trouvée"
    except NotImplementedError:
        raise ValueError("Cette équation n'a pas de solution exacte calculable ici.")
    except (TypeError, ArithmeticError, RecursionError, AttributeError):
        raise ValueError("Ce calcul n'est pas possible pour cette expression.")
    if len(display) > MAX_DISPLAY:
        raise ValueError("Le résultat est trop long pour être affiché.")
    return {
        "input": str(expr),
        "operation": operation,
        "label": OPERATIONS[operation],
        "result": display,
    }


@lru_cache(maxsize=256)
def _run(expr_str, operation):
    if not _SLOTS.acquire(timeout=TIMEOUT):
        raise TimeoutError
    try:
        done = subprocess.run(
            [sys.executable, "-X", "utf8", __file__],
            input=json.dumps([expr_str, operation]),
            capture_output=True, text=True, encoding="utf-8", timeout=TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        raise TimeoutError
    finally:
        _SLOTS.release()
    if done.returncode != 0:
        raise ValueError("Ce calcul n'est pas possible pour cette expression.")
    return json.loads(done.stdout)


def evaluate(expr_str, operation="diff"):
    if operation not in OPERATIONS:
        raise ValueError("Opération inconnue.")
    parse_expression(expr_str)
    try:
        out = _run(expr_str.strip(), operation)
    except TimeoutError:
        raise ValueError("Le calcul prend trop de temps. Essayez une expression plus simple.")
    if "error" in out:
        raise ValueError(out["error"])
    return dict(out)


def _main():
    expr_str, operation = json.loads(sys.stdin.read())
    try:
        out = compute(expr_str, operation)
    except ValueError as e:
        out = {"error": str(e)}
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    _main()
