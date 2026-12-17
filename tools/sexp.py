"""Minimal s-expression reader/writer for KiCad files."""
import re


class Str(str):
    """A quoted string atom."""


_tok = re.compile(r'\s*(?:(\()|(\))|"((?:[^"\\]|\\.)*)"|([^\s()"]+))', re.S)


def parse(text):
    stack = [[]]
    pos = 0
    n = len(text)
    while pos < n:
        m = _tok.match(text, pos)
        if not m:
            if text[pos:].strip() == "":
                break
            raise ValueError("parse error at %d: %r" % (pos, text[pos:pos + 40]))
        pos = m.end()
        if m.group(1):
            stack.append([])
        elif m.group(2):
            lst = stack.pop()
            stack[-1].append(lst)
        elif m.group(3) is not None:
            s = m.group(3).replace('\\"', '"').replace("\\n", "\n").replace("\\\\", "\\")
            stack[-1].append(Str(s))
        else:
            stack[-1].append(m.group(4))
    return stack[0][0]


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def dump(node, indent=0):
    t = "\t" * indent
    if not isinstance(node, list):
        return q(node) if isinstance(node, Str) else str(node)
    # short lists on one line
    if all(not isinstance(x, list) for x in node):
        return t + "(" + " ".join(dump(x) for x in node) + ")"
    out = [t + "(" + " ".join(dump(x) for x in node if not isinstance(x, list))]
    # keep head atoms first, then children
    for x in node:
        if isinstance(x, list):
            out.append(dump(x, indent + 1))
    out.append(t + ")")
    return "\n".join(out)


def find(node, key):
    return [x for x in node if isinstance(x, list) and x and x[0] == key]


def find1(node, key):
    r = find(node, key)
    return r[0] if r else None
