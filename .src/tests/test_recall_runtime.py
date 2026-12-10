from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from support import RepoFieldbookTestCase, SCRIPTS_ROOT, tree_snapshot, write_text

from recall_runtime import load_entries, rank_entries


class RecallRuntimeTests(RepoFieldbookTestCase):
    def memory(self, relative: str, content: str) -> str:
        path = f".repo-fieldbook/{relative}"
        write_text(self.project / path, content)
        return path

    def recall_cli(
        self, query: str, *args: str, output_encoding: str = "utf-8"
    ) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SCRIPTS_ROOT / "run-recall.py"), f"--query={query}", *args],
            cwd=str(self.project),
            env={**self.env(), "PYTHONIOENCODING": output_encoding},
            text=True,
            encoding="utf-8",
            capture_output=True,
        )

    def test_reads_current_and_draft_originals_without_refreshing_state(self):
        current = self.memory(
            "knowledge/shore-gesture/content.md",
            "---\ntype: knowledge\nstatus: active\n---\n"
            "# 河湾右键改道\n\n"
            "## Source\n- `src/InputRouter.cs:42`\n\n"
            "## Summary\n右键事件保留自己的位置。\n",
        )
        draft = self.memory(
            "short-term/knowledge/pending-gesture/content.md",
            "---\ntype: knowledge\nstatus: draft\ncreated: 2024-01-01\n---\n"
            "# 河湾右键改道的复核记录\n\n"
            "## Source\n- `tests/FollowupRouting.cs:12`\n\n"
            "## Summary\n仍需验证连续点击。\n",
        )
        self.memory(".state/repo-fieldbook-session-marker.json", "{}\n")
        before = tree_snapshot(self.project)

        response = self.recall_cli("河湾右键改道")
        self.assertEqual(response.returncode, 0, response.stderr)
        result = json.loads(response.stdout)
        self.assertEqual(result["project_root"], str(self.project.resolve()))
        candidates = {item["path"]: item for item in result["candidates"]}
        self.assertEqual(set(candidates), {current, draft})
        self.assertEqual(candidates[current]["status"], "active")
        self.assertEqual(candidates[draft]["status"], "draft")
        self.assertNotEqual(candidates[current]["layer"], candidates[draft]["layer"])
        self.assertEqual(candidates[current]["category"], "knowledge")
        self.assertEqual(candidates[current]["title"], "河湾右键改道")
        self.assertTrue(candidates[current]["matched"])
        self.assertIn("src/InputRouter.cs:42", json.dumps(candidates[current]["evidence"]))
        self.assertEqual(tree_snapshot(self.project), before)

        project, data, entries = load_entries(self.project)
        self.assertEqual(project, self.project.resolve())
        self.assertEqual(data, self.project.resolve() / ".repo-fieldbook")
        self.assertEqual([item["path"] for item in rank_entries(entries, "inputrouter")], [current])

    def test_exact_source_path_in_body_beats_similar_title_and_source(self):
        current = self.memory(
            "knowledge/live-handler/content.md",
            "# 路线跟随的写回时机\n\n"
            "## Content\n修改Assets/Core/RiverMovement.cs时，先记录实际速度。\n",
        )
        self.memory(
            "knowledge/preview-handler/content.md",
            "# RiverMovement preview adapter\n\n"
            "## Source\n- `Assets/Core/RiverMovementPreview.cs`\n",
        )
        _, _, entries = load_entries(self.project)

        for query in ("Assets/Core/RiverMovement.cs", "请看Assets/Core/RiverMovement.cs里的实现"):
            with self.subTest(query=query):
                candidates = rank_entries(entries, query, limit=2)
                self.assertEqual([item["path"] for item in candidates[:1]], [current])

    def test_spaced_path_uses_full_spelling_and_keeps_case_distinctions(self):
        target = "Assets/Main UI/Widgets/Panel.cs"
        current = self.memory("knowledge/z-ui/content.md", f"# Panel notes\n## Source\n- `{target}:7`\n")
        for index, other in enumerate((
            "Assets/Main Sandbox/Other.cs", "Assets/Other UI/Widgets/Panel.cs", target.lower(),
        )):
            self.memory(f"knowledge/a-{index}/content.md", f"# Other panel\n## Sources\n- `{other}`\n")
        _, _, entries = load_entries(self.project)

        for query in (target, f"检查 `{target}` 的代码"):
            with self.subTest(query=query):
                candidates = rank_entries(entries, query)
                self.assertEqual(candidates[0]["path"], current)
                self.assertIn({"term": target, "field": "exact_reference"}, candidates[0]["matched"])
                self.assertFalse(any(
                    match["field"] == "exact_reference" for candidate in candidates[1:] for match in candidate["matched"]
                ))

    def test_exact_paths_survive_a_spaced_first_directory_or_adjacent_chinese(self):
        for index, (query, target, distractor) in enumerate((
            ("User Tools/Worker.cs", "User Tools/Worker.cs", "Tools/Worker.cs"),
            ("请打开运行/工具/回调.cs里的实现", "运行/工具/回调.cs", "镜像/工具/回调.cs"),
            ("请查看生产/导出/记录.cs的实现", "生产/导出/记录.cs", "产/导出/记录.cs"),
            ("请查看`生产/导入/记录.cs`的实现", "生产/导入/记录.cs", "产/导入/记录.cs"),
            ("src/WorkerCLI.cs causes errors", "src/WorkerCLI.cs", "src/PreviewWorkerCLI.cs"),
        )):
            with self.subTest(query=query):
                target_note = self.memory(f"knowledge/z-{index}/content.md", f"# Entry point\n## Source\n- `{target}`\n")
                self.memory(f"knowledge/a-{index}/content.md", f"# Near match\n## Source\n- `{distractor}`\n")
                response = self.recall_cli(query, "--limit", "1")
                self.assertEqual(response.returncode, 0, response.stderr)
                candidate, = json.loads(response.stdout)["candidates"]
                self.assertEqual(candidate["path"], target_note)
                self.assertIn({"term": target, "field": "exact_reference"}, candidate["matched"])

    def test_unknown_spaced_path_does_not_get_a_precise_suffix_match(self):
        self.memory("knowledge/default-worker/content.md", "# Worker\n\n## Source\n- `Tools/Worker.cs`\n")
        _, _, entries = load_entries(self.project)

        candidates = rank_entries(entries, "User Tools/Worker.cs")

        self.assertFalse(any(match["field"] == "exact_reference" for item in candidates for match in item["matched"]))

    def test_sentence_final_path_outranks_a_same_filename_in_another_directory(self):
        target = self.memory("knowledge/live/content.md", "# Shipping dispatch\n\n## Source\n- `src/live/Callback.cs`\n")
        self.memory("knowledge/preview/content.md", "# Live Callback guide\n\n## Source\n- `src/preview/Callback.cs`\n")
        _, _, entries = load_entries(self.project)

        top, = rank_entries(entries, "check src/live/Callback.cs", limit=1)
        self.assertEqual(top["path"], target)
        self.assertIn({"term": "src/live/Callback.cs", "field": "partial_reference"}, top["matched"])

    def test_markdown_source_with_spaces_does_not_register_its_suffix(self):
        expected = self.memory("knowledge/z-core/content.md", "# Core wiring\n\n## Source\n- `Tools/Worker.cs`\n")
        for index, source in enumerate((
            "- User Tools/Worker.cs", "* User Tools/Worker.cs", "+ User Tools/Worker.cs", "1. User Tools/Worker.cs",
            "- [source](<User Tools/Worker.cs>)", "- [source](<User Tools/Worker.cs#L42-L46>)",
            "- [source](User%20Tools/Worker.cs#L42)",
        )):
            longer = self.memory(f"knowledge/a-helper-{index}/content.md", f"# Tools Worker adapter\n\n## Source\n{source}\n")
            _, _, entries = load_entries(self.project)
            with self.subTest(source=source):
                self.assertEqual(rank_entries(entries, "Tools/Worker.cs", limit=1)[0]["path"], expected)
                longer_entry = next(entry for entry in entries if entry.path == longer)
                self.assertIn("User Tools/Worker.cs", longer_entry.references)
                self.assertNotIn("Tools/Worker.cs", longer_entry.references)

    def test_archived_note_loses_topic_tie_but_is_accessible_by_exact_path(self):
        archived_relative = "knowledge/a-归档路线/content.md"
        archived = self.memory(
            archived_relative,
            "---\nstatus: archived\n---\n# RiverMovement 路由交接\n\n## Summary\n检测重复移动输入。\n",
        )
        current = self.memory(
            "knowledge/z-current-routing/content.md",
            f"---\nstatus: active\n---\n# RiverMovement 路由交接\n\n## Source\n- `{archived}`\n"
            "\n## Summary\n检测重复移动输入。\n",
        )
        _, _, entries = load_entries(self.project)

        by_topic = rank_entries(entries, "RiverMovement 路由交接")
        self.assertEqual([item["path"] for item in by_topic[:1]], [current])

        for query in (archived, archived_relative, f'"{archived_relative}"'):
            with self.subTest(query=query):
                by_path = rank_entries(entries, query)
                self.assertEqual([(item["path"], item["status"]) for item in by_path[:1]], [(archived, "archived")])

    def test_only_exact_code_reference_is_returned_ahead_of_nearby_archives(self):
        archived = self.memory(
            "knowledge/old-handler/content.md",
            "---\nstatus: archived\n---\n# 原始路线实现\n\n## Source\n- `Assets/Core/RiverMovement.cs`\n",
        )
        for name in ("Preview", "Prototype", "Example"):
            self.memory(
                f"knowledge/{name.lower()}/content.md",
                f"# RiverMovement {name}\n\n## Source\n- `Assets/Core/RiverMovement{name}.cs`\n",
            )
        _, _, entries = load_entries(self.project)

        candidates = rank_entries(entries, "Assets/Core/RiverMovement.cs")

        self.assertEqual((candidates[0]["path"], candidates[0]["status"]), (archived, "archived"))

    def test_frontmatter_source_has_the_same_priority_as_source_section(self):
        archived = self.memory(
            "knowledge/a-archive/content.md", "---\nstatus: archived\n---\n# Old handler\n\n## Source\n- `src/Handler.cs`\n",
        )
        current = self.memory(
            "knowledge/z-current/content.md", "---\nstatus: active\nsource: src/Handler.cs\n---\n# Current handler\n",
        )
        _, _, entries = load_entries(self.project)

        self.assertEqual(rank_entries(entries, "src/Handler.cs", 1)[0]["path"], current)
        self.assertEqual(rank_entries(entries, archived, 1)[0]["path"], archived)

    def test_matches_words_exclusive_to_pipeline_description(self):
        pipeline = self.memory(
            "pipelines/run-when-publishing.md",
            "---\ntype: pipeline\nstatus: active\ndescription: Verify the tarball manifest\n---\n"
            "# Review signed outputs\n\n## Steps\nInspect the checksums before shipping.\n",
        )
        _, _, entries = load_entries(self.project)

        candidates = rank_entries(entries, "tarball manifest")

        self.assertEqual([item["path"] for item in candidates], [pipeline])

    def test_fenced_example_is_not_treated_as_a_source_section(self):
        note = self.memory(
            "knowledge/batch-routing/content.md",
            "# BatchRouting\n\n"
            "```markdown\n## Source\n- `examples/Placeholder.cs:5`\n```\n\n"
            "## Sources\n- `src/BatchRouting.cs:12`\n",
        )
        _, _, entries = load_entries(self.project)

        candidates = rank_entries(entries, "BatchRouting")

        self.assertEqual([item["path"] for item in candidates], [note])
        evidence = json.dumps(candidates[0]["evidence"])
        self.assertIn("src/BatchRouting.cs:12", evidence)
        self.assertNotIn("examples/Placeholder.cs:5", evidence)

    def test_cli_accepts_option_like_query_and_outputs_parseable_json_with_ascii_stdout(self):
        note = self.memory(
            "knowledge/fast-mode/content.md",
            "# 快速模式\n\n## Summary\n使用 `--fast-mode` 减少启动步骤。\n",
        )

        response = self.recall_cli("--fast-mode", output_encoding="ascii")

        self.assertEqual(response.returncode, 0, response.stderr)
        candidates = json.loads(response.stdout)["candidates"]
        self.assertEqual([(item["path"], item["title"]) for item in candidates], [(note, "快速模式")])

    def test_returns_no_candidates_for_unrelated_query(self):
        self.memory(
            "knowledge/recording/content.md",
            "# Audio recording\n\n## Summary\nCapture an acoustic guitar track.\n",
        )
        response = self.recall_cli("vulkan swapchain")
        self.assertEqual(response.returncode, 0, response.stderr)
        self.assertEqual(json.loads(response.stdout)["candidates"], [])

    def test_overlapping_chinese_terms_do_not_turn_one_shared_word_into_a_hit(self):
        note = self.memory("knowledge/layout/content.md", "# 客户端布局\n\n## Summary\n调整窗口按钮间距。\n")
        service = self.memory("knowledge/service/content.md", "# 服务器端配置\n\n## Summary\n调整运行参数。\n")
        cleanup = self.memory("knowledge/cleanup/content.md", "# 定时清理策略\n\n## Summary\n凌晨三点移除过期文件。\n")
        _, _, entries = load_entries(self.project)

        self.assertEqual(rank_entries(entries, "客户端证书吊销失败怎么修复"), [])
        self.assertEqual([item["path"] for item in rank_entries(entries, "客户端")], [note])
        self.assertEqual([item["path"] for item in rank_entries(entries, "客户端布局")], [note])
        self.assertEqual(rank_entries(entries, "服务器端证书吊销失败怎么修复"), [])
        self.assertEqual(rank_entries(entries, "服务器端证书吊销失败，服务器端应该怎么排查"), [])
        self.assertEqual([item["path"] for item in rank_entries(entries, "服务器端配置")], [service])
        candidates = rank_entries(entries, "请帮我找到这个项目里关于定时清理策略的原始笔记，并告诉我从哪里开始阅读")
        self.assertEqual([item["path"] for item in candidates], [cleanup])

    def test_explicit_nested_git_root_does_not_borrow_parent_memory(self):
        self.memory("knowledge/parent/content.md", "# Parent-only routing entry\n")
        child_root = self.project / "独立仓库"
        source = child_root / "src"
        source.mkdir(parents=True)
        subprocess.run(["git", "init", str(child_root)], env=self.env(), capture_output=True, check=True)
        before = tree_snapshot(self.project)

        response = self.recall_cli("routing", "--cwd", str(source))
        self.assertEqual(response.returncode, 0, response.stderr)
        result = json.loads(response.stdout)
        self.assertIsNone(result["project_root"])
        self.assertEqual(result["candidates"], [])
        self.assertEqual(tree_snapshot(self.project), before)

    def test_bound_project_fails_before_searching_a_nested_project(self):
        self.memory("knowledge/parent/content.md", "# Parent routing\n")
        child = self.project / "nested"
        write_text(child / ".repo-fieldbook/knowledge/child/content.md", "# NestedOnly routing\n")
        subprocess.run(["git", "init", str(child)], env=self.env(), capture_output=True, check=True)

        response = self.recall_cli("NestedOnly", "--cwd", str(child), "--project-root", str(self.project))

        self.assertNotEqual(response.returncode, 0)
        self.assertEqual(response.stdout, "")
        self.assertIn("project mismatch", response.stderr)

    def test_custom_data_root_requires_project_and_overrides_legacy_default(self):
        self.memory("knowledge/legacy/content.md", "# LegacyRouting\n")
        note = "memory/team/knowledge/current/content.md"
        write_text(self.project / note, "# CurrentRouting\n")

        unbound = self.recall_cli("CurrentRouting", "--data-root", "memory/team")
        self.assertNotEqual(unbound.returncode, 0)
        response = self.recall_cli("CurrentRouting", "--project-root", str(self.project), "--data-root", "memory/team")
        self.assertEqual(response.returncode, 0, response.stderr)
        result = json.loads(response.stdout)
        self.assertEqual(result["data_root"], str(self.project.resolve() / "memory/team"))
        self.assertEqual([item["path"] for item in result["candidates"]], [note])

    def test_custom_data_root_rejects_nested_repo_fieldbook_within_the_worktree(self):
        child_root = self.project / "nested"
        write_text(child_root / ".repo-fieldbook/knowledge/current/content.md", "# Nested memory\n")
        write_text(child_root / "custom/knowledge/private/content.md", "# Nested custom memory\n")

        response = self.recall_cli("memory", "--project-root", str(self.project), "--data-root", "nested/custom")

        self.assertNotEqual(response.returncode, 0)
        self.assertEqual(response.stdout, "")
        self.assertIn("nested project", response.stderr)

    def test_propagates_failure_to_read_an_eligible_note(self):
        failed = self.memory("knowledge/unavailable/content.md", "# Unavailable entry\n")
        self.memory("knowledge/available/content.md", "# Available entry\n")
        read_text = Path.read_text

        def read_with_failure(path, *args, **kwargs):
            if path == self.project / failed:
                raise PermissionError(f"Cannot read {path}")
            return read_text(path, *args, **kwargs)

        with patch.object(Path, "read_text", read_with_failure), self.assertRaises(PermissionError):
            load_entries(self.project)

    def test_propagates_failure_to_traverse_a_knowledge_topic(self):
        failed = self.memory("knowledge/unavailable/content.md", "# Unavailable entry\n")
        self.memory("knowledge/available/content.md", "# Available entry\n")
        lstat = Path.lstat

        def stat_with_failure(path, *args, **kwargs):
            if path == self.project / failed:
                raise PermissionError(f"Cannot access {path}")
            return lstat(path, *args, **kwargs)

        with patch.object(Path, "lstat", stat_with_failure), self.assertRaises(PermissionError):
            load_entries(self.project)

    def test_unreadable_project_boundary_never_causes_parent_recall(self):
        self.memory("knowledge/available/content.md", "# Parent entry\n")
        child = self.project / "nested"
        write_text(child / ".repo-fieldbook/knowledge/available/content.md", "# Child entry\n")
        lstat = Path.lstat

        def stat_with_failure(path, *args, **kwargs):
            if path == child / ".repo-fieldbook":
                raise PermissionError(f"Cannot access {path}")
            return lstat(path, *args, **kwargs)

        with patch.object(Path, "lstat", stat_with_failure), self.assertRaises(PermissionError):
            load_entries(child, project_root=self.project)

    def test_skips_attachments_derived_files_and_linked_notes(self):
        own = self.memory("knowledge/own/content.md", "# Local access contract\n")
        self.memory("knowledge/own/source/private.md", "# Archived source material\n")
        self.memory(".state/graph.md", "# Derived graph\n")
        self.memory("archive/content.md", "# Archived draft\n")
        data = self.project / ".repo-fieldbook"
        external = self.case_root / "external"
        write_text(external / "content.md", "# Unrelated file\n")
        (data / "knowledge/linked-topic").symlink_to(external, target_is_directory=True)
        (data / "knowledge/linked-content").mkdir()
        (data / "knowledge/linked-content/content.md").symlink_to(external / "content.md")
        before = tree_snapshot(self.case_root)

        _, _, entries = load_entries(self.project)
        self.assertEqual([entry.path for entry in entries], [own])
        self.assertEqual(tree_snapshot(self.case_root), before)

    def test_rejects_redirected_memory_root(self):
        external = self.case_root / "external"
        write_text(external / "knowledge/other/content.md", "# Other project entry\n")
        (self.project / ".repo-fieldbook").symlink_to(external, target_is_directory=True)
        before = tree_snapshot(self.case_root)

        response = self.recall_cli("other project")
        self.assertNotEqual(response.returncode, 0)
        self.assertNotIn("Other project entry", response.stdout + response.stderr)
        self.assertEqual(tree_snapshot(self.case_root), before)

    def test_rejects_limits_outside_candidate_budget(self):
        for limit in ("0", "6"):
            with self.subTest(limit=limit):
                response = self.recall_cli("router", "--limit", limit)
                self.assertNotEqual(response.returncode, 0)
