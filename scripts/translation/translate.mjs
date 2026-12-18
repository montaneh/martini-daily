// Batch only public, untranslated text. No API credentials or network calls.
import {readFileSync, writeFileSync} from "node:fs";
import {getLlama, LlamaCompletion} from "node-llama-cpp";

const [modelPath, input, output] = process.argv.slice(2);
const entries = JSON.parse(readFileSync(input, "utf8"));
const llama = await getLlama({build: "never", gpu: process.platform === "linux" ? false : "auto"});
const result = new Array(entries.length);
try {
  const model = await llama.loadModel({modelPath});
  const sequences = Math.min(8, entries.length);
  const context = await model.createContext({sequences, contextSize: 2048, batchSize: 512});
  const prefix = model.tokenize("<｜hy_begin▁of▁sentence｜><｜hy_User｜>", true);
  const suffix = model.tokenize("<｜hy_Assistant｜>", true);
  if (prefix.length !== 2 || suffix.length !== 1) throw Error("Unexpected translation tokenizer");
  let next = 0;
  async function worker() {
    const sequence = context.getSequence();
    const completion = new LlamaCompletion({contextSequence: sequence});
    while (next < entries.length) {
      const index = next++;
      const original = entries[index];
      const source = original.replaceAll("马天尼DAILY", "MontaneDAILY")
        .replaceAll("波士顿动力", "Boston Dynamics").replaceAll("现代汽车", "Hyundai Motor");
      const percentages = s => [...s.matchAll(/\d+(?:\.\d+)?(?=\s*[%％])/g)].map(m => m[0]);
      for (let trial = 0; trial < 2; trial++) {
        const instruction = trial ? "Translate the following text into English. Preserve all numbers, percentages and proper names. Output only the translation:" :
          "将以下文本翻译为英语，注意只需要输出翻译后的结果，不要额外解释：";
        const tokens = [...prefix, ...model.tokenize(instruction + "\n\n" + source, false), ...suffix];
        if (tokens.length > 940) throw Error("Translation input exceeds safe context length");
        await sequence.clearHistory();
        const {response, metadata} = await completion.generateCompletionWithMeta(tokens, {
          temperature: 0, repeatPenalty: false, maxTokens: Math.min(1024, Math.max(80, source.length * 2 + 30))
        });
        const value = response.trim();
        if (metadata.stopReason === "maxTokens" || !/[a-z]/i.test(value) || value === original ||
            !percentages(source).every(number => percentages(value).includes(number)) ||
            /<｜hy_|(.{12,})\1\1/u.test(value)) continue;
        result[index] = value;
        break;
      }
      if (!result[index]) throw Error("Translation needs review at string " + index + ": " + original.slice(0, 70));
    }
  }
  await Promise.all(Array.from({length: sequences}, worker));
  writeFileSync(output, JSON.stringify(result));
} finally {
  await llama.dispose();
}
