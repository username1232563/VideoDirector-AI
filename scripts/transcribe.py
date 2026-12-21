from __future__ import annotations
import json, sys
from pathlib import Path

def main():
    if len(sys.argv) != 4:
        raise SystemExit("Usage: transcribe.py INPUT MODEL_SIZE OUTPUT_SRT")
    source, model_size, output = map(str, sys.argv[1:4])
    if model_size not in {"tiny", "base", "small", "medium"}:
        model_size = "small"
    try:
        from faster_whisper import WhisperModel
    except Exception as exc:
        raise SystemExit("faster-whisper is not installed in this Python environment: " + str(exc))
    model = WhisperModel(model_size, device="auto", compute_type="int8")
    segments, info = model.transcribe(source, vad_filter=True)
    rows = []
    for seg in segments:
        rows.append({"start": round(seg.start, 3), "end": round(seg.end, 3), "text": seg.text.strip()})
    def stamp(seconds):
        ms = int(seconds * 1000)
        hours, ms = divmod(ms, 3600000)
        minutes, ms = divmod(ms, 60000)
        secs, ms = divmod(ms, 1000)
        return f"{hours:02}:{minutes:02}:{secs:02},{ms:03}"
    output_lines = []
    for index, seg in enumerate(rows, 1):
        output_lines.extend([str(index), stamp(seg["start"]) + " --> " + stamp(seg["end"]), seg["text"], ""])
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    Path(output).write_text("\n".join(output_lines), encoding="utf-8")
    print(json.dumps({"language": info.language, "language_probability": round(info.language_probability, 3),
                      "segments": rows, "subtitle_file": output}, ensure_ascii=False))

if __name__ == "__main__":
    main()
