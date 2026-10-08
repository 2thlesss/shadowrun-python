import unittest

from shadowrun_ai_dm.ollama import extract_narration


class OllamaTests(unittest.TestCase):
    def test_extracts_single_json_narration(self):
        content = '{"narration": "Rain needles the alley.", "requested_roll": null}'

        self.assertEqual(extract_narration(content), "Rain needles the alley.")

    def test_extracts_multiple_json_narrations(self):
        content = (
            '{"narration": "The lookout shifts.", "requested_roll": null}\n'
            '{"narration": "The loading bay hums.", "requested_roll": null}'
        )

        self.assertEqual(
            extract_narration(content),
            "The lookout shifts.\n\nThe loading bay hums.",
        )

    def test_keeps_plain_text(self):
        content = "Rain needles the alley."

        self.assertEqual(extract_narration(content), content)


if __name__ == "__main__":
    unittest.main()
