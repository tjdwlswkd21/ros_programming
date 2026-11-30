#!/usr/bin/env python3
"""README.template.md 의 {{code 파일 시작줄}} 자리에 실제 소스의 함수 전체를 그대로 넣어 README.md 를 만든다.
코드를 손으로 옮겨 적지 않으므로 발표자료의 코드는 항상 실제 코드와 같다.
  python3 build_readme.py
"""
import pathlib
import re

V1 = pathlib.Path(__file__).resolve().parent.parent
SRC = V1.parent.parent / "so101-ros2-ws" / "src"
LINK = "../../so101-ros2-ws/src/"


def extract(path, start):
    lines = (SRC / path).read_text().splitlines()
    i = start - 1
    if path.endswith(".py"):  # 들여쓰기로 함수 끝 찾기
        ind = len(lines[i]) - len(lines[i].lstrip())
        j = i + 1
        while j < len(lines) and (not lines[j].strip() or len(lines[j]) - len(lines[j].lstrip()) > ind):
            j += 1
        while not lines[j - 1].strip():
            j -= 1
    else:  # 중괄호 짝으로 함수 끝 찾기
        depth, j, seen = 0, i, False
        while True:
            depth += lines[j].count("{") - lines[j].count("}")
            seen = seen or "{" in lines[j]
            j += 1
            if seen and depth == 0:
                break
    body = lines[i:j]
    ind = min(len(l) - len(l.lstrip()) for l in body if l.strip())
    return "\n".join(l[ind:] for l in body), start, j


def repl(m):
    path, start = m.group(1), int(m.group(2))
    code, a, b = extract(path, start)
    lang = "python" if path.endswith(".py") else "cpp"
    name = path.split("/")[-1]
    return f"📄 [`{name}` L{a}–{b}]({LINK}{path}#L{a}-L{b})\n```{lang}\n{code}\n```"


tpl = (V1 / "README.template.md").read_text()
(V1 / "README.md").write_text(re.sub(r"\{\{code (\S+) (\d+)\}\}", repl, tpl))
print("README.md 생성")
