import unittest

if __package__:
    from .quality import validate_pair
else:
    from quality import validate_pair


ZH = ("在 THINGS-EEG2 的 200 张候选图中，NeuroPlato 以单次脑电检索图片，首选命中率为 34.0%。"
      "把同一张图多次呈现所得的特征取平均后，首选命中率为 96.3%。")
EN = ("On THINGS-EEG2, NeuroPlato achieved 34% top-1 image retrieval accuracy among "
      "200 candidates using single-trial EEG. After averaging features across repeated "
      "presentations of the same image, accuracy reached 96.3%.")


class NumericTests(unittest.TestCase):
    def test_large_units(self):
        zh = "OpenRouter 覆盖 3.13 千万亿个 token、2090 亿次请求。"
        for value in ("3.13 quadrillion", "3,130 trillion", "3,130,000,000,000,000",
                      "3.13 × 10^15", "3.13e15"):
            with self.subTest(value=value):
                self.assertEqual(validate_pair(zh, f"{value} tokens, 209 billion requests."), [])
        for error in ("313 million billion tokens", "3.13 trillion tokens", "313 billion tokens"):
            with self.subTest(error=error):
                self.assertTrue(validate_pair(zh, f"{error}, 209 billion requests."))

    def test_normalized_amounts(self):
        self.assertEqual(validate_pair("88.6 万段录音", "886,000 recordings"), [])
        self.assertEqual(validate_pair("3,000 万至 3,500 万美元", "$30 to 35 million"), [])
        self.assertTrue(validate_pair("726 亿总参数", "7.26 billion total parameters"))

    def test_hyphenated_parameter_counts(self):
        zh = "3.7 亿、13 亿和 27 亿参数"
        en = "370-million-, 1.3-billion- and 2.7-billion-parameter versions"
        self.assertEqual(validate_pair(zh, en), [])
        self.assertEqual(validate_pair(zh, en.replace("-", "‑")), [])
        self.assertTrue(validate_pair(zh, en.replace("1.3-billion", "1.3-million")))
        self.assertTrue(validate_pair(zh, en.replace("2.7-billion", "3.7-billion")))

    def test_percentages(self):
        zh = "从 55％ 升至 91%。"
        self.assertEqual(validate_pair(zh, "Up from 55.0 percent to 91%."), [])
        for en in ("55% to 93%", "91%", "55% to 91% to 99%", "55% to 91 percentage points"):
            with self.subTest(en=en):
                self.assertTrue(validate_pair(zh, en))
        self.assertTrue(validate_pair("8%、8%、5%", "8% and 5%"))
        self.assertEqual(validate_pair("准确率为 82.79%–97.71%", "Accuracy: 82.79%–97.71%"), [])

    def test_percentage_ranges_with_shared_unit(self):
        zh = "两组分别为 98% 至 100% 和 69% 至 86%。"
        self.assertEqual(validate_pair(zh, "The two ranges were 98–100% and 69–86%."), [])
        self.assertEqual(validate_pair("范围为 98 到 100%", "98% to 100%"), [])
        self.assertTrue(validate_pair(zh, "The two ranges were 97–100% and 69–86%."))
        self.assertTrue(validate_pair(zh, "The rates were 100% and 69–86%."))
        self.assertEqual(validate_pair("从 2024 年的 25% 升到 2026 年的 52%。",
                                       "It rose from 25% in 2024 to 52% in 2026."), [])

    def test_fraction_is_not_tenths_of_a_percent(self):
        zh = "约八成半，不能直接读作答对了 85% 的问题。"
        self.assertTrue(validate_pair(zh, "8.5% of baseline, not 85% of all questions."))
        self.assertEqual(validate_pair(zh, "85% of baseline, not 85% of all questions."), [])
        self.assertEqual(validate_pair(zh, "0.85 times baseline, not 85% of all questions."), [])


class RetrievalTests(unittest.TestCase):
    def test_benchmark_summary(self):
        self.assertEqual(validate_pair(ZH, EN), [])
        self.assertEqual(validate_pair("NeuroPlato · 代码", "NeuroPlato · Code"), [])
        self.assertEqual(validate_pair("测试集有 200 张图", "200 test images"), [])

    def test_benchmark_omissions(self):
        for phrase in ("200 candidates", "single-trial", " EEG", "retrieval", "averaging",
                       "repeated", "same image"):
            with self.subTest(phrase=phrase):
                self.assertTrue(validate_pair(ZH, EN.replace(phrase, "")))

    def test_signal_and_results(self):
        self.assertTrue(validate_pair(ZH, EN.replace("image retrieval", "retrieving brainwave images")))
        self.assertTrue(validate_pair(ZH, EN.replace("34%", "96.3%").replace("reached 96.3%", "reached 34%")))
        self.assertEqual(validate_pair(ZH, "Averaging repeated views of the same image yielded 96.3% "
                                       "accuracy with 200 candidates. Single EEG trial retrieval reached 34%."), [])


if __name__ == "__main__":
    unittest.main()
