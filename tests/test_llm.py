import os
import tempfile
import unittest
from unittest.mock import patch

import llm
import rag


class LocalAgentTests(unittest.TestCase):
    def test_model_discovery_lists_only_gguf_files(self):
        with tempfile.TemporaryDirectory(dir=os.path.dirname(__file__)) as folder:
            os.makedirs(os.path.join(folder, "chat"))
            with open(os.path.join(folder, "chat", "model.gguf"), "wb") as file:
                file.write(b"model")
            with open(os.path.join(folder, "chat", "partial.gguf.part"), "wb") as file:
                file.write(b"partial")
            with open(os.path.join(folder, "chat", "readme.txt"), "wb") as file:
                file.write(b"text")

            with patch.object(llm, "MODEL_DIR", folder):
                self.assertEqual(llm.model_ids(), ["chat/model.gguf"])

    def test_model_selection_uses_starter_models_when_installed(self):
        ids = [llm._DEFAULT_CHAT, llm._DEFAULT_EMBED]
        with patch.object(llm, "model_ids", return_value=ids), \
             patch.object(llm.db, "get_setting", return_value=""):
            self.assertEqual(llm.pick("chat"), llm._DEFAULT_CHAT)
            self.assertEqual(llm.pick("embed"), llm._DEFAULT_EMBED)

    def test_gpu_load_failure_retries_the_model_on_cpu(self):
        attempts = []

        class FakeModel:
            pass

        class FakeLlama:
            def __new__(cls, **kwargs):
                attempts.append(kwargs["n_gpu_layers"])
                if kwargs["n_gpu_layers"] != 0:
                    raise RuntimeError("no compatible Vulkan device")
                return FakeModel()

        with tempfile.TemporaryDirectory(dir=os.path.dirname(__file__)) as folder:
            os.makedirs(os.path.join(folder, "chat"))
            with open(os.path.join(folder, *llm._DEFAULT_CHAT.split("/")), "wb") as file:
                file.write(b"model")
            with patch.object(llm, "MODEL_DIR", folder), \
                 patch.object(llm, "_llama_class", return_value=FakeLlama), \
                 patch.object(llm.db, "get_setting", return_value=""), \
                 patch.dict(os.environ, {"SCHOLARIQ_GPU_LAYERS": "-1"}):
                llm._instances.clear()
                llm._gpu_fallback.clear()
                self.assertIsInstance(llm._load("chat"), FakeModel)
                self.assertEqual(llm._gpu_fallback["chat"], "GPU offload was unavailable; using CPU.")
                llm._instances.clear()
                llm._gpu_fallback.clear()
        self.assertEqual(attempts, [-1, 0])

    def test_chat_adds_scholariq_instructions_without_replacing_feature_prompt(self):
        class FakeModel:
            def create_chat_completion(self, **kwargs):
                self.messages = kwargs["messages"]
                return {"choices": [{"message": {"content": " grounded answer "}}]}

        model = FakeModel()
        with patch.object(llm, "_load", return_value=model):
            self.assertEqual(llm.chat([{"role": "system", "content": "Return JSON."},
                                       {"role": "user", "content": "Create cards."}]), "grounded answer")
        self.assertIn("You are ScholarIQ", model.messages[0]["content"])
        self.assertIn("Return JSON.", model.messages[0]["content"])

    def test_streaming_removes_reasoning_tags_split_across_chunks(self):
        class FakeModel:
            def create_chat_completion(self, **kwargs):
                return iter([
                    {"choices": [{"delta": {"content": "visible "}}]},
                    {"choices": [{"delta": {"content": "<thi"}}]},
                    {"choices": [{"delta": {"content": "nk>private</think>answer"}}]},
                ])

        with patch.object(llm, "_load", return_value=FakeModel()):
            self.assertEqual("".join(llm.chat_stream([{"role": "user", "content": "Explain."}])), "visible answer")

    def test_prof_pilot_keeps_page_references_out_of_answer_body(self):
        hits = [{"label": "Part 1", "doc": "notes.txt", "text": "Chlorophyll absorbs light."}]
        result = rag._finish(
            "Blackbody radiation is important (Page 7–8). It appears in notes (Page 8, notes.txt). "
            "The same topic is in another source (Slide 4, deck.pptx).",
            hits)
        self.assertEqual(result["answer"], "Blackbody radiation is important. It appears in notes. The same topic is in another source.")
        self.assertTrue(result["from_notes"])
        self.assertEqual(len(result["sources"]), 1)

    def test_prof_pilot_prompt_requests_markdown_and_separate_sources(self):
        hits = [{"id": 1, "label": "Page 3", "doc": "notes.pdf", "text": "Atoms have discrete energy levels."}]
        with patch.object(rag, "budget", return_value={"k": 1, "ctx": 1000}), \
             patch.object(rag, "_memory", return_value=("", [], [])), \
             patch.object(rag, "retrieve", return_value=hits):
            messages, _, _ = rag.prepare("Explain atomic energy levels.")
        self.assertIn("Do not mention page numbers or include inline source citations", messages[0]["content"])
        self.assertIn("**bold** key terms", messages[0]["content"])


if __name__ == "__main__":
    unittest.main()
