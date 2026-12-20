"""Show proposed settings for Paper 1.21.11 without writing server files."""

import argparse
import json
import math
from pathlib import Path
import re
import sys

import yaml


PROFILES = Path(__file__).resolve().parent / "profiles"
LIMIT = 256 * 1024
FILES = {
    "server.properties": (("view-distance",), ("simulation-distance",)),
    "config/paper-global.yml": tuple(
        ("chunk-loading-basic", f"player-max-chunk-{kind}-rate") for kind in ("generate", "load", "send")
    ),
    "config/paper-world-defaults.yml": (("chunks", "max-auto-save-chunks-per-tick"),),
}
WORLD_SETTING = FILES["config/paper-world-defaults.yml"][0]
WHITESPACE = " \t\f"
PROPERTY = re.compile(r"((?:\\.|[^=:\\ \t\f])+)(.*)")


class InputError(ValueError):
    pass


def read_text(file: Path) -> str:
    if not file.is_file():
        raise InputError("expected a regular file")
    try:
        with file.open("rb") as source:
            data = source.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise InputError("file exceeds 256 KiB")
        return data.decode("utf-8-sig")
    except (OSError, UnicodeError) as error:
        raise InputError("could not read file as UTF-8") from error


def logical_lines(source: str):
    pending = ""
    continuing = False
    for line in re.split(r"\r\n|\r|\n", source):
        line = line.lstrip(WHITESPACE)
        if not continuing and (not line or line.startswith(("#", "!"))):
            continue
        continuing = (len(line) - len(line.rstrip("\\"))) % 2 == 1
        pending += line[:-1] if continuing else line
        if not continuing:
            yield pending
            pending = ""
    if pending:
        yield pending


def unescape(value: str) -> str:
    return re.sub(
        r"\\(?:u([0-9a-fA-F]{4})|(.))",
        lambda match: chr(int(match[1], 16)) if match[1] else {
            "t": "\t", "n": "\n", "r": "\r", "f": "\f"
        }.get(match[2], match[2]),
        value,
    )


def distances(source: str) -> dict:
    settings = {}
    for line in logical_lines(source):
        matched = PROPERTY.fullmatch(line)
        if not matched:
            continue
        name = unescape(matched[1])
        if (name,) not in FILES["server.properties"]:
            continue
        raw = matched[2].lstrip(WHITESPACE)
        raw = unescape(raw[1:].lstrip(WHITESPACE) if raw.startswith(("=", ":")) else raw).strip()
        settings[name] = int(raw) if re.fullmatch(r"[+-]?[0-9]{1,9}", raw) else "invalid"
    return settings


class ConfigLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node)
            if not isinstance(key, (str, int)) or key in result:
                raise InputError("duplicate or unsupported YAML key")
            result[key] = self.construct_object(value_node, deep=deep)
        return result


def paper_yaml(source: str) -> dict:
    try:
        for event in yaml.parse(source, Loader=yaml.SafeLoader):
            if getattr(event, "anchor", None):
                raise InputError("YAML anchors and aliases are unsupported")
        content = yaml.load(source, Loader=ConfigLoader)
    except (yaml.YAMLError, RecursionError, ValueError) as error:
        if isinstance(error, InputError):
            raise
        raise InputError("invalid or unsupported YAML") from error
    if content is None:
        return {}
    if not isinstance(content, dict):
        raise InputError("expected a YAML mapping")
    return content


def selected(document: dict, path: tuple[str, ...]) -> int | float | str | None:
    node = document
    for part in path:
        if not isinstance(node, dict):
            return "invalid"
        if part not in node:
            return None
        node = node[part]
    if type(node) not in (int, float) or (type(node) is float and not math.isfinite(node)):
        return "invalid"
    if path[0] in {"view-distance", "simulation-distance"} and (type(node) is not int or not 3 <= node <= 32):
        return "invalid"
    if path[0] == "chunk-loading-basic" and not (node == -1 or 0 < node <= 100_000):
        return "invalid"
    if path == WORLD_SETTING and (type(node) is not int or not 0 <= node <= 100_000):
        return "invalid"
    return node


def load_config(root: Path, file: str) -> dict:
    try:
        source = read_text(root / file)
        return distances(source) if file.endswith(".properties") else paper_yaml(source)
    except InputError as error:
        raise InputError(f"{file}: {error}") from error


def plan(profile: str, server: Path | None, worlds: list[Path]) -> dict:
    files = []
    for file, paths in FILES.items():
        template = load_config(PROFILES / profile, file)
        actual = load_config(server, file) if server else {}
        for path in paths:
            after = selected(template, path)
            if type(after) not in (int, float):
                raise InputError("Bundled profile contains an invalid setting.")
            before = selected(actual, path)
            entry = {"file": file, "setting": ".".join(path), "recommended": after}
            if server:
                entry.update(current=before, change=before != after)
            files.append(entry)
    overrides = []
    for index, file in enumerate(worlds, start=1):
        try:
            explicit = selected(paper_yaml(read_text(file)), WORLD_SETTING)
        except InputError as error:
            raise InputError(f"World override {index}: {error}") from error
        if explicit is not None:
            overrides.append({"input": index, "setting": ".".join(WORLD_SETTING), "current": explicit})
    return {"target": "Paper 1.21.11", "profile": profile, "settings": files, "world_overrides": overrides}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=("balanced", "compact"))
    parser.add_argument("--server", type=Path, help="Compare against a saved copy of the server folder")
    parser.add_argument("--world-config", type=Path, action="append", default=[], help="Read a per-world Paper override")
    args = parser.parse_args()
    try:
        print(json.dumps(plan(args.profile, args.server, args.world_config), indent=2))
    except InputError as error:
        print(f"paper-perf: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
