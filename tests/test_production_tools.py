import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import agent


class ProductionToolTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.old_data = agent.DATA
        agent.DATA = Path(self.temp.name)
        self.addCleanup(setattr, agent, "DATA", self.old_data)
        self.project_id = "project_test"
        self.root = agent.DATA / "projects" / self.project_id
        for folder in ("media/originals", "media/audio", "media/generated", "exports", "scripts", "references", "logs"):
            (self.root / folder).mkdir(parents=True, exist_ok=True)
        self.media = []
        for media_id, name in (("v1", "clip1.mp4"), ("v2", "clip2.mp4"), ("a1", "voice1.wav"), ("a2", "voice2.wav")):
            relative = ("media/audio/" if name.endswith(".wav") else "media/originals/") + name
            path = self.root / relative
            path.write_bytes(b"x" * 2048)
            self.media.append({"id": media_id, "name": name, "relative_path": relative, "size_bytes": 2048})
        (self.root / "project.json").write_text(json.dumps({"id": self.project_id, "name": "Test", "media": self.media}), encoding="utf-8")

    def test_character_requires_permission_confirmation(self):
        with self.assertRaisesRegex(ValueError, "Confirm"):
            agent._create_character({"project_id": self.project_id, "name": "Nova"})
        result = agent._create_character({
            "project_id": self.project_id, "name": "Nova",
            "visual_description": "Animated blue-haired character",
            "fixed_identity": "Blue hair, round glasses",
            "consent_confirmed": True
        })
        self.assertEqual(result["character"]["fixed_identity"], "Blue hair, round glasses")

    def test_shot_list_requires_existing_characters(self):
        agent._create_character({
            "project_id": self.project_id, "name": "Nova",
            "visual_description": "Animated character", "fixed_identity": "Blue hair",
            "consent_confirmed": True
        })
        result = agent._save_shot_list({
            "project_id": self.project_id,
            "scenes": [{"title": "Party", "event": "Party", "characters": ["Nova"], "action": "Waves"}]
        })
        self.assertEqual(result["scene_count"], 1)
        with self.assertRaisesRegex(ValueError, "Create character profiles first"):
            agent._save_shot_list({
                "project_id": self.project_id,
                "scenes": [{"title": "Unknown", "event": "Party", "characters": ["Missing"], "action": "Waves"}]
            })

    def test_comfy_placeholders_are_replaced_recursively(self):
        value = {"1": {"inputs": {"text": "{{PROMPT}}", "seed": "{{SEED}}"}}}
        result = agent._replace_placeholders(value, {"{{PROMPT}}": "A safe scene", "{{SEED}}": 42})
        self.assertEqual(result["1"]["inputs"], {"text": "A safe scene", "seed": "42"})

    def test_episode_export_registers_new_file(self):
        with patch.object(agent.shutil, "which", return_value="ffmpeg"):
            def fake_run(cmd, **kwargs):
                Path(cmd[-1]).write_bytes(b"mp4" * 1000)
                return SimpleNamespace(returncode=0, stderr="")
            with patch.object(agent.subprocess, "run", side_effect=fake_run):
                result = agent._assemble_episode({"project_id": self.project_id, "video_media_ids": ["v1", "v2"]})
        self.assertTrue((self.root / result["export"]["relative_path"]).is_file())
        self.assertEqual(result["export"]["metadata_status"], "final-episode-export")

    def test_piper_tool_creates_and_registers_wav(self):
        model = self.root / "voice.onnx"
        model.write_bytes(b"model")
        def fake_piper(cmd, **kwargs):
            Path(cmd[cmd.index("-f") + 1]).write_bytes(b"wav" * 1000)
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        with patch.object(agent, "get_settings", return_value={"piper_model_path": str(model)}), \
             patch.object(agent, "_configured_file", return_value=model), \
             patch.object(agent.subprocess, "run", side_effect=fake_piper):
            result = agent._generate_voice_line({"project_id": self.project_id, "text": "Hei, dette er en test."})
        self.assertEqual(result["audio"]["metadata_status"], "generated-dialogue-audio")

    def test_musetalk_adapter_uses_separate_source_and_cleans_job_folder(self):
        repo = self.root / "MuseTalk"
        (repo / "scripts").mkdir(parents=True)
        (repo / "scripts" / "inference.py").write_text("# upstream placeholder", encoding="utf-8")
        (repo / "musetalk").mkdir()
        py = self.root / "python.exe"; py.write_bytes(b"exe")
        unet = self.root / "unet.pth"; unet.write_bytes(b"weights")
        config = self.root / "musetalk.json"; config.write_text("{}", encoding="utf-8")
        whisper = self.root / "whisper"; whisper.mkdir()
        settings = {"musetalk_dir": str(repo), "musetalk_python": str(py), "musetalk_unet": str(unet),
                    "musetalk_unet_config": str(config), "musetalk_whisper_dir": str(whisper)}
        def fake_run(cmd, **kwargs):
            work = repo / cmd[cmd.index("--result_dir") + 1]
            output = work / "v15" / "lip_synced.mp4"
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(b"mp4" * 1000)
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        with patch.object(agent, "get_settings", return_value=settings), patch.object(agent.subprocess, "run", side_effect=fake_run):
            result = agent._lip_sync_with_musetalk({"project_id": self.project_id, "video_media_id": "v1", "audio_media_id": "a1"})
        self.assertEqual(result["video"]["metadata_status"], "musetalk-lip-synced-video")
        self.assertEqual(list(repo.glob("vd_job_*")), [])



    def test_render_episode_orchestrates_video_voice_and_export(self):
        image = self.root / "references" / "nova.png"
        image.write_bytes(b"image")
        self.media.append({"id": "img1", "name": "nova.png", "relative_path": "references/nova.png", "size_bytes": 5})
        (self.root / "project.json").write_text(json.dumps({"id": self.project_id, "name": "Test", "media": self.media}), encoding="utf-8")
        (self.root / "characters.json").write_text(json.dumps([{
            "id": "nova-id", "name": "Nova", "fixed_identity": "Blue hair and round glasses",
            "visual_description": "Animated character", "reference_media_ids": ["img1"]
        }]), encoding="utf-8")
        (self.root / "scripts" / "shotlist.json").write_text(json.dumps({
            "scenes": [{"title": "Party", "event": "Birthday", "location": "Rooftop",
                        "characters": ["Nova"], "outfit_changes": "Silver jacket",
                        "action": "waves to camera", "dialogue": "Welcome to the party!"}]
        }), encoding="utf-8")
        (self.root / "workflows").mkdir(exist_ok=True)
        (self.root / "workflows" / "video.json").write_text(json.dumps({
            "1": {"class_type": "LoadImage", "inputs": {"image": "reference.png"}}
        }), encoding="utf-8")
        model = self.root / "voice.onnx"
        model.write_bytes(b"model")
        settings = {"piper_model_path": str(model), "musetalk_dir": "", "musetalk_python": "",
                    "musetalk_unet": "", "musetalk_unet_config": "", "musetalk_whisper_dir": ""}
        generated_video = {"id": "generated-video", "name": "scene.mp4", "relative_path": "media/generated/scene.mp4"}
        generated_audio = {"id": "generated-audio", "name": "voice.wav", "relative_path": "media/audio/voice.wav"}
        final_video = {"id": "final-video", "name": "scene-with-audio.mp4", "relative_path": "media/generated/final.mp4"}
        export = {"id": "episode-export", "name": "episode.mp4", "relative_path": "exports/episode.mp4"}
        with patch.object(agent, "get_settings", return_value=settings), \
             patch.object(agent, "_configured_file", return_value=model), \
             patch.object(agent, "_comfyui_status", return_value={"online": True}), \
             patch.object(agent, "_upload_reference_to_comfyui", return_value={"name": "nova.png"}), \
             patch.object(agent, "_submit_comfyui_workflow", return_value={"prompt_id": "prompt-1"}), \
             patch.object(agent, "_comfyui_request", return_value={"prompt-1": {"status": {"completed": True, "status_str": "success"}}}), \
             patch.object(agent, "_get_comfyui_job", return_value={"outputs": [generated_video]}), \
             patch.object(agent, "_generate_voice_line", return_value={"audio": generated_audio}), \
             patch.object(agent, "_mux_audio_to_video", return_value=final_video), \
             patch.object(agent, "_assemble_episode", return_value={"export": export}):
            result = agent._render_episode({"project_id": self.project_id, "workflow_name": "video.json"})
        self.assertEqual(result["status"], "completed")
        manifest = json.loads((self.root / "production.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["scenes"][0]["final_scene_media_id"], "final-video")
        self.assertEqual(manifest["export_media_id"], "episode-export")

if __name__ == "__main__":
    unittest.main()
