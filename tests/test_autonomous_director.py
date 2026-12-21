import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import agent


class AutonomousEpisodeDirectorTests(unittest.TestCase):
    def test_tool_budget_supports_full_episode_workflow(self):
        self.assertGreaterEqual(agent.MAX_TOOL_ROUNDS, 8)

    def test_episode_pipeline_tools_are_registered(self):
        for name in ("get_project_details", "list_characters", "list_comfyui_workflows",
                     "get_tool_status", "save_shot_list", "render_episode"):
            self.assertIn(name, agent.FUNCTIONS)

    def test_episode_render_tool_is_exposed_to_qwen(self):
        exposed = {
            item["function"]["name"]
            for item in agent.TOOL_DEFS
            if item.get("type") == "function"
        }
        self.assertIn("render_episode", exposed)
        self.assertIn("save_shot_list", exposed)


if __name__ == "__main__":
    unittest.main()
