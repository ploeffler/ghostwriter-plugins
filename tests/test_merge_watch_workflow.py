"""Wächter-Anbindung und Release-Reihenfolge (#1593, Q424)."""

import pathlib
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"


def load(name):
    return yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))


def triggers(data):
    # PyYAML liest das Schlüsselwort `on` als Wahrheitswert True.
    return data[True]


class MergeWatchWorkflowTests(unittest.TestCase):
    """Der Wächter läuft hier, die Logik steht im Hauptrepository."""

    def setUp(self):
        self.path = WORKFLOWS / "merge-watch.yml"
        self.data = yaml.safe_load(self.path.read_text(encoding="utf-8"))
        self.steps = self.data["jobs"]["merge"]["steps"]
        self.run = " ".join(step.get("run", "") for step in self.steps)

    def test_starts_after_validate(self):
        self.assertEqual(triggers(self.data)["workflow_run"]["workflows"], ["validate"])

    def test_label_and_manual_start(self):
        self.assertEqual(triggers(self.data)["issues"]["types"], ["labeled"])
        self.assertEqual(triggers(self.data)["workflow_dispatch"]["inputs"]["dry_run"]["type"], "boolean")

    def test_needs_write_permissions(self):
        permissions = self.data["permissions"]
        for name in ("contents", "pull-requests", "issues", "actions"):
            self.assertEqual(permissions.get(name), "write", name)

    def test_uses_watch_from_core(self):
        checkouts = [step for step in self.steps if str(step.get("uses", "")).startswith("actions/checkout")]
        self.assertEqual(checkouts[0]["with"]["repository"], "ploeffler/GhostWriter")
        self.assertIn("ghostwriter/scripts/merge_watch.py", self.run)

    def test_watch_runs_for_this_repository_with_validate(self):
        self.assertIn('--repo "$GITHUB_REPOSITORY"', self.run)
        self.assertIn("--version-repo ploeffler/GhostWriter", self.run)
        self.assertIn("--check validate", self.run)
        self.assertIn("--optional-check ''", self.run)
        self.assertIn("--queue-issue 0", self.run)
        self.assertIn("--validate-workflow validate.yml", self.run)

    def test_boundary_comes_from_repository_variable(self):
        env = [step["env"] for step in self.steps if step.get("env", {}).get("AUTO_MERGE_BIS")][0]
        self.assertEqual(env["AUTO_MERGE_BIS"], "${{ vars.AUTO_MERGE_BIS }}")
        self.assertIn('--bis "$AUTO_MERGE_BIS"', self.run)

    def test_only_canonical_repository(self):
        self.assertIn("github.repository == 'ploeffler/ghostwriter-plugins'", self.data["jobs"]["merge"]["if"])


class ValidateWorkflowTests(unittest.TestCase):
    def test_validate_can_be_started_after_merge(self):
        self.assertIn("workflow_dispatch", triggers(load("validate.yml")))


class TagPluginWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.data = load("tag-plugin.yml")

    def test_tag_is_manual_only(self):
        self.assertEqual(list(triggers(self.data)), ["workflow_dispatch"])

    def test_dry_run_before_the_real_tag(self):
        inputs = triggers(self.data)["workflow_dispatch"]["inputs"]
        self.assertEqual(inputs["dry_run"]["type"], "boolean")
        step = self.data["jobs"]["tag"]["steps"][-1]
        self.assertEqual(step["env"]["DRY_RUN"], "${{ inputs.dry_run }}")
        self.assertIn("Trockenlauf", step["run"])


class ReleaseOrderTests(unittest.TestCase):
    def test_readme_names_watch_boundary_and_tag(self):
        for name in ("README.md", "README.en.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            for needle in ("merge-bereit", "AUTO_MERGE_BIS", "Plugin-Tag setzen"):
                self.assertIn(needle, text, f"{name}: {needle}")


if __name__ == "__main__":
    unittest.main()
