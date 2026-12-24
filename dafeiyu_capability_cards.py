"""Standalone declarative skill-card loader, validator and matcher."""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path

ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MODES = {"chat", "group"}


@dataclass
class SkillCard:
    id: str
    name: str
    desc: str
    prompt: str
    keywords: list[str]
    min_hits: int = 1
    modes: tuple[str, ...] = ("chat",)
    enabled: bool = True
    tools: tuple[str, ...] = ()
    version: int = 1
    path: Path | None = None

    @classmethod
    def from_file(cls, path: str | Path) -> "SkillCard":
        p = Path(path)
        d = json.loads(p.read_text(encoding="utf-8"))
        errs = validate_dict(d, p.parent.name)
        if errs:
            raise ValueError("; ".join(errs))
        when = d.get("when") or {}
        return cls(id=d["id"], name=d["name"], desc=d["desc"], prompt=d["prompt"],
                   keywords=list(when["keywords"]), min_hits=int(when.get("min_hits", 1)),
                   modes=tuple(d.get("modes") or ["chat"]), enabled=bool(d.get("enabled", True)),
                   tools=tuple(d.get("tools") or []), version=int(d.get("version", 1)), path=p)


def validate_dict(d: dict, dirname: str | None = None) -> list[str]:
    errs = []
    required = ["id", "name", "desc", "version", "enabled", "modes", "when", "prompt", "tools", "config"]
    errs += [f"missing {k}" for k in required if k not in d]
    if errs:
        return errs
    if not isinstance(d["id"], str) or not ID_RE.fullmatch(d["id"]):
        errs.append("bad id")
    elif dirname and d["id"] != dirname:
        errs.append("id must equal directory name")
    if not d["name"] or not d["desc"] or not d["prompt"]:
        errs.append("name/desc/prompt must not be empty")
    if not isinstance(d["enabled"], bool):
        errs.append("enabled must be bool")
    modes = d.get("modes") or []
    if not modes or not set(modes) <= MODES:
        errs.append("bad modes")
    when = d.get("when") or {}
    if not isinstance(when.get("keywords"), list) or not when["keywords"]:
        errs.append("when.keywords required")
    if int(when.get("min_hits", 1)) < 1:
        errs.append("min_hits >= 1")
    return errs


class SkillKit:
    def __init__(self, skills_dir: str | Path):
        self.skills_dir = Path(skills_dir)
        self.cards: list[SkillCard] = []
        self.broken: list[tuple[str, str]] = []
        if self.skills_dir.exists():
            for p in sorted(self.skills_dir.glob("*/skill.json")):
                if p.parent.name.startswith(("_", ".")):
                    continue
                try:
                    self.cards.append(SkillCard.from_file(p))
                except Exception as e:
                    self.broken.append((p.parent.name, str(e)))

    def match(self, message: str, mode: str = "chat") -> list[SkillCard]:
        msg = message.lower().replace(" ", "")
        hits = []
        for card in self.cards:
            if not card.enabled or mode not in card.modes:
                continue
            kws = [k.lower().replace(" ", "") for k in card.keywords]
            matched = sum(1 for k in kws if k and k in msg)
            if matched >= card.min_hits:
                hits.append((matched, card.id, card))
        hits.sort(key=lambda x: (-x[0], x[1]))
        return [c for _, _, c in hits]

    def assemble(self, message: str, mode: str = "chat") -> str:
        return "\n\n".join(c.prompt for c in self.match(message, mode))


def create_skill(skills_dir: str | Path, skill_id: str, name: str, desc: str, keywords: list[str], prompt: str) -> Path:
    folder = Path(skills_dir) / skill_id
    folder.mkdir(parents=True, exist_ok=True)
    data = {"id": skill_id, "name": name, "desc": desc, "version": 1, "enabled": True, "modes": ["chat"],
            "when": {"keywords": keywords, "min_hits": 1}, "prompt": prompt, "tools": [], "config": {}}
    p = folder / "skill.json"
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def demo() -> None:
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        create_skill(td, "weather", "天气提醒", "问天气时提醒带伞", ["天气", "下雨"], "先看天气再提醒带伞。")
        kit = SkillKit(td)
        print("cards:", [c.id for c in kit.cards], "broken:", kit.broken)
        print("match 天气:", [c.id for c in kit.match("今天天气怎么样")])
        print("group match:", kit.match("今天天气怎么样", "group"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="dafeiyu skill cards")
    sub = ap.add_subparsers(dest="cmd")
    l = sub.add_parser("list"); l.add_argument("dir")
    m = sub.add_parser("match"); m.add_argument("dir"); m.add_argument("text"); m.add_argument("--mode", default="chat")
    sub.add_parser("demo")
    args = ap.parse_args(argv)
    if args.cmd in {"list", "match"}:
        kit = SkillKit(args.dir)
        if args.cmd == "list":
            print("\n".join(c.id for c in kit.cards))
        else:
            print(kit.assemble(args.text, args.mode))
    else:
        demo()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
