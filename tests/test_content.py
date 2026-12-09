"""Payload integrity and engineering-behaviour consistency checks."""
import json
import re
import unittest

from helpers import PAYLOAD, REPO, V11_FIXTURE, V12_FIXTURE

from nae_installer import payload as payload_mod
from nae_installer.frontmatter import parse, validate
from nae_installer.fsops import sha256_bytes

NE = PAYLOAD / "native-engineering"

# Locked v1.1 allocations. Changing any of these is a behaviour change (MAJOR/MINOR
# release decision), not a refactor.
AGENTS = {
    "code-explorer": ("haiku", "low", "Read, Glob, Grep"),
    "deep-explorer": ("sonnet", "medium", "Read, Glob, Grep"),
    "quick-implementer": ("sonnet", "low", "Read, Glob, Grep, Edit, Write"),
    "implementer": ("sonnet", "medium", "Read, Glob, Grep, Edit, Write, Bash"),
    "complex-implementer": ("opus", "high", "Read, Glob, Grep, Edit, Write, Bash"),
    "code-validator": ("haiku", "low", "Read, Glob, Grep, Bash"),
    "code-reviewer": ("sonnet", "medium", "Read, Glob, Grep"),
    "critical-reviewer": ("opus", "high", "Read, Glob, Grep"),
    "commit-pusher": ("haiku", "low", "Read, Glob, Grep, Bash"),
}


class Payload(unittest.TestCase):
    def test_payload_loads_and_checksums_match(self):
        p = payload_mod.load()
        self.assertEqual(p.version, (REPO / "VERSION").read_text().strip())
        self.assertEqual(len(p.files), 13)

    def test_payload_json_is_current(self):
        import subprocess
        import sys
        r = subprocess.run([sys.executable, str(REPO / "scripts" / "build_payload.py"),
                            "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_changelog_mentions_version(self):
        v = (REPO / "VERSION").read_text().strip()
        self.assertIn("## [%s]" % v, (REPO / "CHANGELOG.md").read_text())

    def test_payload_is_lf_ascii(self):
        for p in PAYLOAD.rglob("*.md"):
            data = p.read_bytes()
            self.assertNotIn(b"\r", data, p.name)
            data.decode("ascii")


class Agents(unittest.TestCase):
    def test_exactly_nine_agents(self):
        self.assertEqual({p.stem for p in (PAYLOAD / "agents").glob("*.md")}, set(AGENTS))

    def test_frontmatter_valid_and_locked(self):
        for name, (model, effort, tools) in AGENTS.items():
            text = (PAYLOAD / "agents" / (name + ".md")).read_text()
            self.assertEqual(validate(text, name), [], name)
            meta, body = parse(text)
            self.assertEqual((meta["model"], meta["effort"], meta["tools"]),
                             (model, effort, tools), name)
            self.assertEqual(meta["permissionMode"], "default", name)
            self.assertIn("If authorization is unclear, stop.", body, name)

    def test_agents_identical_to_v11(self):
        compat = json.loads((REPO / "compat" / "v1.1.0.json").read_text())
        for name in AGENTS:
            data = (PAYLOAD / "agents" / (name + ".md")).read_bytes()
            self.assertEqual(sha256_bytes(data), compat["files"]["agents/%s.md" % name])

    def test_read_only_agents_cannot_write(self):
        for name in ("code-explorer", "deep-explorer", "code-reviewer", "critical-reviewer"):
            tools = AGENTS[name][2]
            for t in ("Edit", "Write", "Bash"):
                self.assertNotIn(t, tools, name)


class Fixtures(unittest.TestCase):
    def test_fixture_hashes_match_compat(self):
        for fixture, compat_name in ((V11_FIXTURE, "v1.1.0.json"), (V12_FIXTURE, "v1.2.0.json")):
            compat = json.loads((REPO / "compat" / compat_name).read_text())
            found = [p for p in fixture.rglob("*") if p.is_file()]
            self.assertTrue(found, fixture)
            for p in found:
                rel = p.relative_to(fixture).as_posix()
                self.assertEqual(sha256_bytes(p.read_bytes()), compat["files"][rel],
                                 "%s vs %s" % (rel, compat_name))


class Instructions(unittest.TestCase):
    # NOTE: the wording tests below are static text checks on the shipped
    # instructions. They do not (and cannot) test model behaviour.
    def setUp(self):
        self.eng = (NE / "ENGINEERING.md").read_text()
        self.routing = (NE / "SUBAGENT_ROUTING.md").read_text()
        self.res = (NE / "RESOURCE_MANAGEMENT.md").read_text()
        self.rtk = (NE / "RTK_OUTPUT.md").read_text()

    def test_core_files_identity(self):
        v11 = json.loads((REPO / "compat" / "v1.1.0.json").read_text())
        v12 = json.loads((REPO / "compat" / "v1.2.0.json").read_text())
        self.assertEqual(sha256_bytes((NE / "ENGINEERING.md").read_bytes()),
                         v11["files"]["native-engineering/ENGINEERING.md"])
        self.assertEqual(sha256_bytes((NE / "RTK_OUTPUT.md").read_bytes()),
                         v12["files"]["native-engineering/RTK_OUTPUT.md"])

    def test_rtk_split_is_verbatim(self):
        v11 = (V11_FIXTURE / "native-engineering" / "RESOURCE_MANAGEMENT.md").read_text()
        _head, section = v11.split("\n## RTK Output Handling and Precedence\n")
        self.assertEqual(self.rtk, "# RTK Output Handling and Precedence\n" + section.rstrip("\n") + "\n")

    def test_planning_and_approval_protocol(self):
        for phrase in ("Precedence: this planning and approval protocol takes precedence",
                       "none of them may skip, shorten or pre-empt an approval gate",
                       "Stop and await explicit approval",
                       "No response is not approval.",
                       "Explicit requests to implement immediately or skip planning waive "
                       "the planning gate only",
                       "Approval covers only the current plan.",
                       "Never commit, push, deploy, or perform destructive operations without "
                       "specific authorization.",
                       "Do not claim success without evidence."):
            self.assertIn(phrase, self.eng)

    def test_routing_names_match_agents(self):
        mentioned = set(re.findall(r"\b([a-z]+(?:-[a-z]+)+)\b", self.routing))
        mentioned = {m for m in mentioned if m in AGENTS or m.endswith(("-explorer",
                     "-implementer", "-validator", "-reviewer", "-pusher"))}
        self.assertEqual(mentioned - set(AGENTS), set(), "unknown agents referenced")
        for name in AGENTS:
            if name != "commit-pusher":
                self.assertIn(name, self.routing)
        self.assertIn("Commit/push only when explicitly authorized", self.routing)
        self.assertIn("Before implementation approval, restrict delegation to read-only",
                      self.routing)

    def test_rtk_precedence_preserved(self):
        self.assertIn("The planning and approval protocol in ENGINEERING.md takes precedence "
                      "over both.", self.rtk)
        self.assertIn("including RTK.md", self.rtk)
        self.assertNotIn("## RTK Output", self.res)
        self.assertIn("RTK_OUTPUT.md", self.res)

    def test_block_imports_are_payload_files(self):
        p = payload_mod.load()
        for rtk in (False, True):
            for imp in p.imports(rtk):
                self.assertTrue((PAYLOAD / imp).is_file(), imp)
        self.assertNotIn("native-engineering/RTK_OUTPUT.md", p.imports(False))


class RoutingWording(unittest.TestCase):
    """Static wording checks (not model-behaviour tests)."""

    def setUp(self):
        self.r = (NE / "SUBAGENT_ROUTING.md").read_text()
        self.m = (NE / "RESOURCE_MANAGEMENT.md").read_text()

    def assertAll(self, text, phrases):
        for ph in phrases:
            self.assertIn(ph, text)

    def test_sonnet_default_and_exceptions(self):
        self.assertAll(self.r, (
            "within the Sonnet-configured agents' capability, delegation is the default",
            "including handoff cost exceeding benefit",
            "Existing main-session context alone is not such a reason",
            "Delegation is never mandatory.",
            "Execute directly for trivial or single-location edits"))

    def test_handoff_fields_and_budgets(self):
        self.assertAll(self.r, (
            "objective, approved scope, owned files, relevant decisions and dependencies, "
            "constraints and prohibited changes, acceptance criteria, verification",
            "about 100-200 tokens simple, 200-500 standard, 500-1,000 complex",
            "never omit authorization, security, architecture or acceptance constraints"))

    def test_report_rules(self):
        self.assertAll(self.r, (
            "compact pass/fail for routine success",
            "full detail for important failures, security findings and unresolved risks"))

    def test_accountability(self):
        self.assertAll(self.r, (
            "Implementation plans name the executor for each substantial package",
            "these are commitments, not mandates",
            "Report meaningful executor changes with reasons",
            "Re-approval is needed only if scope, architecture, risk or another approved "
            "constraint materially changes",
            "never silently abandon the approved delegation strategy",
            "package count, delegated versus direct, agents invoked",
            "configured versus observed models",
            "Counts describe; they are not targets.",
            "Never invent token counts, savings, model usage or compliance evidence."))

    def test_preserved_rules(self):
        self.assertAll(self.r, (
            "Standing authorization: The user authorizes automatic subagent delegation",
            "restrict delegation to read-only investigation, analysis, and review",
            "immediate-execution exception in ENGINEERING.md",
            "at most two repair attempts",
            "Commit/push only when explicitly authorized",
            "No recursive spawning, duplicated work",
            "Escalate to a more capable agent after uncertainty or failure",
            "Implementation (after approval)"))
        self.assertNotIn("300 words", self.r)

    def test_review_gap_assertions(self):
        self.assertAll(self.r, (
            "non-overlapping writes",
            "Reviewers report findings, not edits",
            "main session verifies staged scope and destination",
            "Implementation agents may modify files only after explicit approval",
            "For substantial tasks only",
            "100-250 tokens"))
        low = self.r.lower()
        self.assertNotIn("must delegate", low)
        self.assertNotIn("always delegate", low)

    def test_model_labels_match_agents(self):
        labels = re.findall(r"\b([a-z]+(?:-[a-z]+)+) \((Haiku|Sonnet|Opus)\)", self.r)
        self.assertEqual(len(labels), 4)
        for name, model in labels:
            self.assertEqual(AGENTS[name][0], model.lower(), name)

    def test_size_guideline(self):
        # ~3K characters is a soft maintainability guideline; this ceiling only
        # catches bloat, it is not a target.
        self.assertLessEqual(len(self.r), 4500)

    def test_resource_management(self):
        self.assertAll(self.m, (
            "least costly capable executor",
            "total expected consumption",
            "Do not delegate solely to reduce main-session context.",
            "Do not claim savings without evidence.",
            "If the user reports limited quota",
            "per RTK_OUTPUT.md",
            "Do not invent quota readings."))
