"""Safe AST-whitelisted SymPy engine (zero eval / sympify execution risk)."""
import ast
import sympy as sp

X = sp.Symbol("x")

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
    return _translate(tree)


def evaluate(expr_str, operation="diff"):
    if operation not in OPERATIONS:
        raise ValueError("Opération inconnue.")
    expr = parse_expression(expr_str)
    if operation == "diff":
        res = sp.simplify(sp.diff(expr, X))
        display = str(res)
    elif operation == "integrate":
        res = sp.integrate(expr, X)
        display = f"{res} + C"
    elif operation == "expand":
        res = sp.expand(expr)
        display = str(res)
    elif operation == "factor":
        res = sp.factor(expr)
        display = str(res)
    else:  # solve
        sols = sp.solve(sp.Eq(expr, 0), X)
        display = ", ".join(str(s) for s in sols) if sols else "Aucune solution trouvée"
    return {
        "input": str(expr),
        "operation": operation,
        "label": OPERATIONS[operation],
        "result": display,
    }
