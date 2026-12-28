# S 式（KiCad のファイル形式）の読み書き。
class Sym(str):
    """引用符なしの語。"""


def parse(text):
    pos = 0
    n = len(text)
    stack = [[]]
    while pos < n:
        c = text[pos]
        if c in " \t\r\n":
            pos += 1
        elif c == "(":
            new = []
            stack[-1].append(new)
            stack.append(new)
            pos += 1
        elif c == ")":
            stack.pop()
            pos += 1
        elif c == '"':
            pos += 1
            buf = []
            while text[pos] != '"':
                if text[pos] == "\\":
                    pos += 1
                    ch = text[pos]
                    buf.append({"n": "\n", "t": "\t"}.get(ch, ch))
                else:
                    buf.append(text[pos])
                pos += 1
            pos += 1
            stack[-1].append("".join(buf))
        else:
            start = pos
            while pos < n and text[pos] not in " \t\r\n()":
                pos += 1
            stack[-1].append(Sym(text[start:pos]))
    return stack[0]


def dump(node, indent=0):
    if isinstance(node, Sym):
        return str(node)
    if isinstance(node, str):
        return '"' + node.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    if isinstance(node, (int, float)):
        return ("%.4f" % node).rstrip("0").rstrip(".") if isinstance(node, float) else str(node)
    simple = all(not isinstance(x, list) for x in node)
    if simple or len(dump_flat(node)) < 100:
        return dump_flat(node)
    head = []
    rest = list(node)
    while rest and not isinstance(rest[0], list):
        head.append(dump(rest.pop(0)))
    pad = "  " * (indent + 1)
    return "(" + " ".join(head) + "\n" + "\n".join(pad + dump(x, indent + 1) for x in rest) + "\n" + "  " * indent + ")"


def dump_flat(node):
    if isinstance(node, list):
        return "(" + " ".join(dump_flat(x) for x in node) + ")"
    return dump(node)


def find(node, name):
    return [x for x in node if isinstance(x, list) and x and x[0] == name]


def first(node, name):
    r = find(node, name)
    return r[0] if r else None
