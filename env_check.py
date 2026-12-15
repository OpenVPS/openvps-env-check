#!/usr/bin/env python3
"""openvps-env-check: compare a .env file with its template and report drift.

Checks for keys that are missing, keys that are not in the template, empty
values, leftover placeholder values, duplicate keys and unparsable lines.
Values are never printed, so the output is safe to paste into a CI log.
"""

import argparse
import json
import re
import sys

ASSIGN = re.compile(r"^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$")
ANGLE = re.compile(r"^<.*>$")

PLACEHOLDER_WORDS = (
    "changeme", "change_me", "change-me", "your_", "your-", "yourkey",
    "your_key", "xxx", "todo", "fixme", "placeholder", "dummy",
    "replace_me", "replace-me", "insert_", "some_secret", "example.com",
    "password_here", "secret_here",
)

ERROR_KINDS = ("missing", "empty", "placeholder", "duplicate", "syntax")


def split_value(raw):
    """Strip surrounding quotes and a trailing inline comment."""
    value = raw.strip()
    if not value:
        return ""
    if value[0] in "'\"":
        end = value.find(value[0], 1)
        return value[1:] if end == -1 else value[1:end]
    cut = value.find(" #")
    if cut != -1:
        value = value[:cut]
    return value.strip()


def looks_like_placeholder(value):
    if not value:
        return False
    if ANGLE.match(value):
        return True
    lowered = value.lower()
    return any(word in lowered for word in PLACEHOLDER_WORDS)


def parse(path, role):
    """Return (entries, order, findings) for one env file."""
    entries = {}
    order = []
    findings = []
    try:
        with open(path, "r", encoding="utf-8") as handle:
            lines = handle.readlines()
    except OSError as exc:
        sys.stderr.write("openvps-env-check: cannot read %s: %s\n"
                         % (path, exc.strerror))
        raise SystemExit(2)
    for number, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = ASSIGN.match(line)
        if not match:
            findings.append({
                "kind": "syntax", "key": None, "line": number, "role": role,
                "message": "not a KEY=value assignment",
            })
            continue
        key = match.group(1)
        value = split_value(match.group(2))
        if key in entries:
            findings.append({
                "kind": "duplicate", "key": key, "line": number, "role": role,
                "message": "%s is set twice, first on line %d"
                           % (key, entries[key]["line"]),
            })
            continue
        entries[key] = {"value": value, "line": number}
        order.append(key)
    return entries, order, findings


def compare(env, env_order, template, template_order, opts):
    findings = []
    ignore = set(opts.ignore or ())
    allow_empty = set(opts.allow_empty or ())

    for key in template_order:
        if key in ignore or key in env:
            continue
        findings.append({
            "kind": "missing", "key": key, "line": None, "role": "env",
            "message": "%s is in the template but not in the env file" % key,
        })

    for key in env_order:
        if key in ignore:
            continue
        value = env[key]["value"]
        line = env[key]["line"]
        if not value:
            if key not in allow_empty:
                findings.append({
                    "kind": "empty", "key": key, "line": line, "role": "env",
                    "message": "%s has an empty value" % key,
                })
        elif looks_like_placeholder(value):
            findings.append({
                "kind": "placeholder", "key": key, "line": line, "role": "env",
                "message": "%s still looks like a placeholder value" % key,
            })
        if key not in template and not opts.allow_extra:
            findings.append({
                "kind": "extra", "key": key, "line": line, "role": "env",
                "message": "%s is set in the env file but not in the template" % key,
            })
    return findings


def render_text(env_path, template_path, env, template, findings, errors, warnings):
    out = []
    out.append("openvps-env-check")
    out.append("  env file:  %s (%d keys)" % (env_path, len(env)))
    out.append("  template:  %s (%d keys)" % (template_path, len(template)))
    if not findings:
        out.append("")
        out.append("OK: no problems found.")
        return "\n".join(out)
    out.append("")
    for kind, title in (("missing", "missing from env"),
                        ("empty", "empty values"),
                        ("placeholder", "placeholder values"),
                        ("duplicate", "duplicate keys"),
                        ("syntax", "unparsable lines"),
                        ("extra", "not in template")):
        group = [item for item in findings if item["kind"] == kind]
        if not group:
            continue
        label = "warning" if kind == "extra" else "error"
        out.append("%s (%d %s%s)" % (title, len(group), label,
                                     "" if len(group) == 1 else "s"))
        for item in group:
            where = "line %d: " % item["line"] if item["line"] else ""
            out.append("  - %s%s" % (where, item["message"]))
        out.append("")
    out.append("summary: %d error%s, %d warning%s"
               % (errors, "" if errors == 1 else "s",
                  warnings, "" if warnings == 1 else "s"))
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="openvps-env-check",
        description="Compare a .env file with its template and report drift.",
    )
    parser.add_argument("--env", default=".env",
                        help="env file to check (default: .env)")
    parser.add_argument("--template", default=".env.example",
                        help="reference template (default: .env.example)")
    parser.add_argument("--allow-empty", action="append", metavar="KEY",
                        help="key that may be empty (repeatable)")
    parser.add_argument("--ignore", action="append", metavar="KEY",
                        help="key to skip entirely (repeatable)")
    parser.add_argument("--allow-extra", action="store_true",
                        help="do not warn about keys that are not in the template")
    parser.add_argument("--strict", action="store_true",
                        help="treat warnings as failures")
    parser.add_argument("--json", action="store_true", help="JSON output")
    opts = parser.parse_args(argv)

    env, env_order, env_findings = parse(opts.env, "env")
    template, template_order, template_findings = parse(opts.template, "template")
    findings = compare(env, env_order, template, template_order, opts)
    findings.extend(env_findings)
    findings.extend(template_findings)

    errors = len([item for item in findings if item["kind"] in ERROR_KINDS])
    warnings = len(findings) - errors

    if opts.json:
        print(json.dumps({
            "ok": errors == 0 and (warnings == 0 or not opts.strict),
            "env": opts.env,
            "template": opts.template,
            "env_keys": len(env),
            "template_keys": len(template),
            "errors": errors,
            "warnings": warnings,
            "findings": findings,
        }, indent=2))
    else:
        print(render_text(opts.env, opts.template, env, template,
                          findings, errors, warnings))

    if errors or (opts.strict and warnings):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
