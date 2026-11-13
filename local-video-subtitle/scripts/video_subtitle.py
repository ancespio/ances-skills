#!/usr/bin/env python
"""本地 Whisper 转写、人工校词、硬字幕压制和可选合并。"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")

MODEL_ID = "openai/whisper-large-v3-turbo"
SAMPLE_RATE = 16000
BLOCK_SECONDS = 600
OVERLAP_SECONDS = 5
MAX_CUE_CHARS = 38
SENTENCE_ENDINGS = tuple("。！？；")
UNCERTAIN_MARKERS = ("[听不清]", "[称呼待确认]")


class ToolError(RuntimeError):
    pass


def run_text(args: list[str], cwd: Path | None = None) -> str:
    result = subprocess.run(
        args,
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode:
        detail = result.stderr.strip()[-3000:]
        raise ToolError(f"命令失败：{args[0]}\n{detail}")
    return result.stdout


def require_media_tools() -> None:
    missing = [name for name in ("ffmpeg", "ffprobe") if shutil.which(name) is None]
    if missing:
        raise ToolError(f"找不到 {', '.join(missing)}；请先安装 FFmpeg 并加入 PATH。")


def probe(path: Path) -> dict:
    data = json.loads(
        run_text(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_streams",
                "-show_format",
                "-of",
                "json",
                str(path),
            ]
        )
    )
    video = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    audio = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    if video is None or audio is None:
        raise ToolError(f"需要至少一个视频流和一个音频流：{path}")
    duration = float(data.get("format", {}).get("duration", video.get("duration", 0)))
    if duration <= 0:
        raise ToolError(f"无法读取媒体时长：{path}")
    return {
        "duration": duration,
        "width": int(video.get("width", 0)),
        "height": int(video.get("height", 0)),
        "video_codec": video.get("codec_name", ""),
        "frame_rate": video.get("avg_frame_rate") or video.get("r_frame_rate", ""),
        "audio_codec": audio.get("codec_name", ""),
        "sample_rate": audio.get("sample_rate", ""),
        "channels": audio.get("channels", ""),
    }


def source_record(path: Path, index: int) -> dict:
    path = path.expanduser().resolve()
    if not path.is_file():
        raise ToolError(f"找不到输入视频：{path}")
    stat = path.stat()
    stem = re.sub(r"[<>:\"/\\|?*'\x00-\x1f]+", "_", path.stem).strip(" .") or f"video_{index:02d}"
    return {
        "index": index,
        "source": str(path),
        "name": path.name,
        "stem": stem[:80],
        "size": stat.st_size,
        "mtime_ns": stat.st_mtime_ns,
        "media": probe(path),
        "review_csv": f"review/{index:02d}_{stem[:80]}_校订.csv",
        "draft_txt": f"draft/{index:02d}_{stem[:80]}_初稿.txt",
    }


def verify_source(record: dict) -> Path:
    path = Path(record["source"])
    if not path.is_file():
        raise ToolError(f"源视频已移动或不存在：{path}")
    stat = path.stat()
    if stat.st_size != record["size"] or stat.st_mtime_ns != record["mtime_ns"]:
        raise ToolError(f"源视频在转写后发生变化，已停止以免时间轴错配：{path}")
    return path


def save_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def load_asr(download_model: bool):
    try:
        import numpy as np
        import torch
        from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor, pipeline
    except ImportError as exc:
        raise ToolError("需要已有的 numpy、torch 和 transformers；本工具不会自动安装 Python 包。") from exc

    cuda = torch.cuda.is_available()
    device = "cuda:0" if cuda else "cpu"
    device_index = 0 if cuda else -1
    dtype = torch.float16 if cuda else torch.float32
    local_only = not download_model
    try:
        processor = AutoProcessor.from_pretrained(MODEL_ID, local_files_only=local_only)
        model = AutoModelForSpeechSeq2Seq.from_pretrained(
            MODEL_ID,
            dtype=dtype,
            low_cpu_mem_usage=False,
            use_safetensors=True,
            attn_implementation="sdpa",
            local_files_only=local_only,
        ).to(device)
    except Exception as exc:
        if local_only:
            raise ToolError(
                f"本机未找到可用的模型缓存。确认网络可访问后，重新运行并加 --download-model。\n{exc}"
            ) from exc
        raise ToolError(f"加载 Whisper 模型失败：{exc}") from exc

    asr = pipeline(
        "automatic-speech-recognition",
        model=model,
        tokenizer=processor.tokenizer,
        feature_extractor=processor.feature_extractor,
        dtype=dtype,
        device=device_index,
        batch_size=1,
    )
    print(f"Whisper 已加载：{MODEL_ID}，设备 {device}，精度 {dtype}。")
    return asr, np


def format_time(seconds: float, separator: str = ".") -> str:
    millis = max(0, round(seconds * 1000))
    hours, millis = divmod(millis, 3_600_000)
    minutes, millis = divmod(millis, 60_000)
    secs, millis = divmod(millis, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}{separator}{millis:03d}"


def parse_time(value: str) -> float:
    match = re.fullmatch(r"(\d+):(\d{2}):(\d{2})[.,](\d{1,3})", value.strip())
    if not match:
        raise ValueError(f"时间格式应为 HH:MM:SS.mmm：{value!r}")
    h, m, s, ms = match.groups()
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms.ljust(3, "0")) / 1000


def decode_audio(path: Path, np):
    result = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(path),
            "-map",
            "0:a:0",
            "-vn",
            "-ac",
            "1",
            "-ar",
            str(SAMPLE_RATE),
            "-f",
            "s16le",
            "pipe:1",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if result.returncode:
        detail = result.stderr.decode("utf-8", "replace")[-3000:]
        raise ToolError(f"FFmpeg 解码音轨失败：{path}\n{detail}")
    if not result.stdout:
        raise ToolError(f"没有读到音频样本：{path}")
    return np.frombuffer(result.stdout, dtype="<i2").astype(np.float32) / 32768.0


def transcribe_video(path: Path, asr, np, language: str) -> list[dict]:
    print(f"解码音轨：{path.name}")
    audio = decode_audio(path, np)
    duration = len(audio) / SAMPLE_RATE
    rows = []
    blocks = math.ceil(duration / BLOCK_SECONDS)
    generate_kwargs = {
        "language": language,
        "task": "transcribe",
        "condition_on_prev_tokens": False,
        "no_speech_threshold": 0.6,
        "logprob_threshold": -1.0,
        "compression_ratio_threshold": 1.35,
        "temperature": (0.0, 0.2, 0.4, 0.6, 0.8, 1.0),
    }
    for block in range(blocks):
        core_start = block * BLOCK_SECONDS
        core_end = min((block + 1) * BLOCK_SECONDS, duration)
        input_start = max(0.0, core_start - OVERLAP_SECONDS)
        input_end = min(duration, core_end + OVERLAP_SECONDS)
        start = int(input_start * SAMPLE_RATE)
        end = int(input_end * SAMPLE_RATE)
        result = asr(
            {"array": audio[start:end], "sampling_rate": SAMPLE_RATE},
            return_timestamps=True,
            generate_kwargs=generate_kwargs,
        )
        for chunk in result.get("chunks", []):
            text = chunk.get("text", "").strip()
            timestamps = chunk.get("timestamp")
            if not text or not timestamps:
                continue
            local_start = 0.0 if timestamps[0] is None else float(timestamps[0])
            local_end = input_end - input_start if timestamps[1] is None else float(timestamps[1])
            absolute_start = max(0.0, input_start + local_start)
            absolute_end = min(duration, input_start + local_end)
            center = (absolute_start + absolute_end) / 2
            if core_start <= center < core_end and absolute_end > absolute_start:
                rows.append(
                    {
                        "start": format_time(absolute_start),
                        "end": format_time(absolute_end),
                        "text": text.replace("\r", " ").replace("\n", " "),
                    }
                )
        print(f"  已完成区段 {block + 1}/{blocks}（{core_end / 60:.1f}/{duration / 60:.1f} 分钟）")
    if not rows:
        print("  没有识别到带时间戳的语音片段。")
    return rows


def write_review(job: Path, record: dict, rows: list[dict]) -> None:
    csv_path = job / record["review_csv"]
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=("start", "end", "text"), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    text_path = job / record["draft_txt"]
    text_path.parent.mkdir(parents=True, exist_ok=True)
    text = "\n".join(f"[{row['start']} - {row['end']}] {row['text']}" for row in rows)
    text_path.write_text(text + ("\n" if text else ""), encoding="utf-8", newline="\n")


def load_manifest(job: Path) -> dict:
    path = job / "job.json"
    if not path.is_file():
        raise ToolError(f"任务目录中没有 job.json：{job}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != 1:
        raise ToolError("不支持的任务清单版本。")
    return data


def prepare(args) -> None:
    require_media_tools()
    job = args.job.expanduser().resolve()
    if args.resume:
        if not job.is_dir():
            raise ToolError(f"不能恢复：任务目录不存在：{job}")
        manifest = load_manifest(job)
        stored_sources = [v["source"] for v in manifest["videos"]]
        if args.videos and [str(p.expanduser().resolve()) for p in args.videos] != stored_sources:
            raise ToolError("恢复时的视频列表与 job.json 不一致。")
        for record in manifest["videos"]:
            verify_source(record)
        pending = [v for v in manifest["videos"] if not (job / v["review_csv"]).is_file()]
    else:
        if not args.videos:
            raise ToolError("首次 prepare 必须提供至少一个视频文件。")
        if job.exists():
            raise ToolError(f"任务目录已存在，不会覆盖：{job}。若继续未完成转写，请加 --resume。")
        records = [source_record(path, i) for i, path in enumerate(args.videos, 1)]
        manifest = {
            "schema": 1,
            "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "model": MODEL_ID,
            "language": args.language,
            "videos": records,
        }
        pending = records

    if not pending:
        print("所有视频已有校订 CSV；没有重新转写。")
        return

    asr, np = load_asr(args.download_model)
    if not args.resume:
        job.parent.mkdir(parents=True, exist_ok=True)
        job.mkdir()
        (job / "review").mkdir()
        (job / "draft").mkdir()
        save_json(job / "job.json", manifest)

    for record in pending:
        path = verify_source(record)
        rows = transcribe_video(path, asr, np, manifest["language"])
        write_review(job, record, rows)
        print(f"  校订稿：{job / record['review_csv']}")
    print("转写完成。请只编辑 review CSV 的 text 列，然后运行 render。")


def read_review(path: Path, duration: float) -> list[tuple[float, float, str]]:
    if not path.is_file():
        raise ToolError(f"找不到校订 CSV：{path}")
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None or not {"start", "end", "text"}.issubset(reader.fieldnames):
            raise ToolError(f"CSV 必须包含 start,end,text 三列：{path}")
        cues = []
        for line, row in enumerate(reader, 2):
            try:
                start, end = parse_time(row["start"]), parse_time(row["end"])
            except (TypeError, ValueError) as exc:
                raise ToolError(f"{path} 第 {line} 行时间无效：{exc}") from exc
            text = (row.get("text") or "").replace("\r", " ").replace("\n", " ").strip()
            if not text:
                continue
            if start < 0 or end <= start or end > duration + 1:
                raise ToolError(f"{path} 第 {line} 行时间超出视频范围或顺序错误。")
            cues.append((start, end, text))
    return cues


def split_long_text(start: float, end: float, text: str) -> list[tuple[float, float, str]]:
    clauses = [part for part in re.split(r"(?<=[，。！？；])", text) if part]
    parts = []
    for clause in clauses:
        while len(clause) > MAX_CUE_CHARS:
            cut = MAX_CUE_CHARS
            for punctuation in "，、；：":
                pos = clause.rfind(punctuation, 0, MAX_CUE_CHARS)
                if pos >= MAX_CUE_CHARS // 2:
                    cut = max(cut if cut != MAX_CUE_CHARS else 0, pos + 1)
            parts.append(clause[:cut])
            clause = clause[cut:]
        if clause:
            parts.append(clause)
    if len(parts) <= 1:
        return [(start, end, text)]
    total = sum(len(part) for part in parts)
    out, cursor = [], start
    for index, part in enumerate(parts):
        next_cursor = end if index == len(parts) - 1 else cursor + (end - start) * len(part) / total
        out.append((cursor, next_cursor, part))
        cursor = next_cursor
    return out


def wrap_caption(text: str, width: int = 19) -> str:
    if len(text) <= width:
        return text
    cut = width
    for i, char in enumerate(text[: width + 1]):
        if char in "，、；：":
            cut = i + 1
    if cut < width // 2:
        cut = width
    return text[:cut] + "\n" + text[cut:]


def build_srt(rows: list[tuple[float, float, str]]) -> str:
    cues = []
    for start, end, text in rows:
        cues.extend(split_long_text(start, end, text))

    merged = []
    current = None
    for start, end, text in cues:
        if current is None:
            current = [start, end, text]
            continue
        gap = start - current[1]
        span = end - current[0]
        joined = current[2] + ("，" if gap > 0.12 else "") + text
        can_merge = (
            gap <= 0.25
            and span <= 5.0
            and len(joined) <= 34
            and (current[1] - current[0] < 1.6 or len(current[2]) < 7)
            and not current[2].endswith(SENTENCE_ENDINGS)
            and not any(marker in joined for marker in UNCERTAIN_MARKERS)
        )
        if can_merge:
            current = [current[0], end, joined]
        else:
            merged.append(tuple(current))
            current = [start, end, text]
    if current:
        merged.append(tuple(current))

    trimmed = []
    for start, end, text in merged:
        if end - start > 6.0 and len(text) < MAX_CUE_CHARS:
            end = min(end, start + max(3.0, min(5.5, len(text) / 2.8)))
        trimmed.extend(split_long_text(start, end, text))

    lines = []
    previous_end = 0.0
    for index, (start, end, text) in enumerate(trimmed, 1):
        start = max(start, previous_end)
        if end <= start:
            end = start + 0.8
        lines.extend(
            [
                str(index),
                f"{format_time(start, ',')} --> {format_time(end, ',')}",
                wrap_caption(text),
                "",
            ]
        )
        previous_end = end
    return "\n".join(lines)


def encoder_choice(preference: str) -> str:
    encoders = run_text(["ffmpeg", "-hide_banner", "-encoders"])
    if preference == "nvenc":
        if "h264_nvenc" not in encoders:
            raise ToolError("FFmpeg 没有 h264_nvenc 编码器。")
        return "nvenc"
    if preference == "libx264":
        if "libx264" not in encoders:
            raise ToolError("FFmpeg 没有 libx264 编码器。")
        return "libx264"
    if "h264_nvenc" in encoders:
        return "nvenc"
    if "libx264" in encoders:
        return "libx264"
    raise ToolError("FFmpeg 没有可用的 H.264 编码器。")


def subtitle_style(args) -> str:
    return (
        f"FontName={args.font_name},FontSize={args.font_size},"
        "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
        f"Outline={args.outline},Shadow={args.shadow},MarginV={args.margin_v},"
        "Alignment=2,BorderStyle=1"
    )


def render_video(
    source: Path,
    srt_name: str,
    output: Path,
    record: dict,
    encoder: str,
    copy_audio: bool,
    normalize_audio: bool,
    style: str,
    cwd: Path,
) -> dict:
    if output.exists():
        raise ToolError(f"输出已存在，不会覆盖：{output}")
    graph = f"subtitles=filename='{srt_name}':force_style='{style}'"
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-nostdin",
        "-n",
        "-i",
        str(source),
        "-map",
        "0:v:0",
        "-map",
        "0:a:0",
        "-vf",
        graph,
    ]
    if encoder == "nvenc":
        cmd += ["-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq", "-rc", "vbr", "-cq", "22", "-b:v", "0"]
    else:
        cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "20"]
    cmd += ["-profile:v", "high", "-pix_fmt", "yuv420p"]
    if copy_audio:
        cmd += ["-c:a", "copy"]
    else:
        cmd += ["-c:a", "aac", "-b:a", "192k"]
        if normalize_audio:
            cmd += ["-ar", "48000", "-ac", "2"]
    cmd += ["-movflags", "+faststart", str(output)]
    run_text(cmd, cwd=cwd)
    out = probe(output)
    expected = record["media"]
    if out["video_codec"] != "h264" or (out["width"], out["height"]) != (expected["width"], expected["height"]):
        raise ToolError(f"输出视频编码或分辨率不符合预期：{output}")
    if not out["audio_codec"]:
        raise ToolError(f"输出中缺少音轨：{output}")
    if abs(out["duration"] - expected["duration"]) > 1.0:
        raise ToolError(f"输出时长与源视频相差超过 1 秒：{output}")
    return out


def merge_videos(files: list[Path], output: Path, render_dir: Path) -> dict:
    signatures = []
    for path in files:
        info = probe(path)
        signatures.append(
            (info["video_codec"], info["width"], info["height"], info["frame_rate"], info["audio_codec"], info["sample_rate"], info["channels"])
        )
    if len(set(signatures)) != 1:
        raise ToolError("各成片的视频/音频参数不一致，已保留单片；不能安全地无重编码合并。")
    listing = render_dir / "concat_list.txt"
    listing.write_text("".join(f"file '{path.name}'\n" for path in files), encoding="utf-8", newline="\n")
    run_text(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostdin",
            "-n",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            listing.name,
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            str(output),
        ],
        cwd=render_dir,
    )
    return probe(output)


def render(args) -> None:
    require_media_tools()
    job = args.job.expanduser().resolve()
    manifest = load_manifest(job)
    records = manifest["videos"]
    for record in records:
        verify_source(record)

    if args.merge:
        dimensions = {(r["media"]["width"], r["media"]["height"]) for r in records}
        frame_rates = {r["media"]["frame_rate"] for r in records}
        if len(dimensions) > 1 or len(frame_rates) > 1:
            raise ToolError("输入视频分辨率或帧率不同；请先分别处理，当前工具不自动缩放/改帧率。")

    cues_by_record = []
    for record in records:
        rows = read_review(job / record["review_csv"], record["media"]["duration"])
        if not rows:
            raise ToolError(f"校订稿没有字幕内容：{job / record['review_csv']}")
        cues_by_record.append(rows)

    render_dir = args.render_dir.expanduser().resolve() if args.render_dir else job / "rendered"
    if render_dir.exists() and any(render_dir.iterdir()):
        raise ToolError(f"渲染目录非空，不会覆盖：{render_dir}。请指定新的 --render-dir。")
    render_dir.mkdir(parents=True, exist_ok=True)
    encoder = encoder_choice(args.encoder)
    all_audio_aac = all(r["media"]["audio_codec"] == "aac" for r in records)
    audio_signatures = {(r["media"]["audio_codec"], r["media"]["sample_rate"], r["media"]["channels"]) for r in records}
    copy_audio_for_all = all_audio_aac and len(audio_signatures) == 1
    style = subtitle_style(args)
    outputs, report = [], []

    for record, rows in zip(records, cues_by_record):
        prefix = f"{record['index']:02d}_{record['stem']}"
        srt_name = f"{prefix}_字幕.srt"
        text_path = render_dir / f"{prefix}_校订文字稿.txt"
        srt_path = render_dir / srt_name
        text_path.write_text(
            "\n".join(f"[{format_time(a)} - {format_time(b)}] {text}" for a, b, text in rows) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        srt_path.write_text(build_srt(rows), encoding="utf-8", newline="\n")
        output = render_dir / f"{prefix}_嵌入字幕.mp4"
        info = render_video(
            Path(record["source"]),
            srt_name,
            output,
            record,
            encoder,
            copy_audio_for_all if args.merge else record["media"]["audio_codec"] == "aac",
            args.merge and not copy_audio_for_all,
            style,
            render_dir,
        )
        outputs.append(output)
        report.append({"source": record["source"], "output": str(output), "media": info})
        print(f"已完成并核对：{output}")

    if args.merge:
        merged = render_dir / "合并字幕视频.mp4"
        if merged.exists():
            raise ToolError(f"合并输出已存在，不会覆盖：{merged}")
        merged_info = merge_videos(outputs, merged, render_dir)
        report.append({"output": str(merged), "media": merged_info, "method": "FFmpeg concat stream copy"})
        print(f"已无重编码合并：{merged}")
    save_json(render_dir / "report.json", {"encoder": encoder, "model": MODEL_ID, "outputs": report})


def doctor(_args) -> None:
    require_media_tools()
    import torch
    import transformers
    import numpy

    filters = run_text(["ffmpeg", "-hide_banner", "-filters"])
    encoders = run_text(["ffmpeg", "-hide_banner", "-encoders"])
    print(f"Python: {sys.version.split()[0]}")
    print(f"Transformers: {transformers.__version__}")
    print(f"PyTorch: {torch.__version__}")
    print(f"NumPy: {numpy.__version__}")
    print(f"CUDA: {'可用（' + torch.cuda.get_device_name(0) + '）' if torch.cuda.is_available() else '不可用，将使用 CPU'}")
    print(f"FFmpeg subtitles filter: {'可用' if ' subtitles ' in filters else '未找到'}")
    print(f"H.264 NVENC: {'可用' if 'h264_nvenc' in encoders else '不可用'}")
    print(f"H.264 libx264: {'可用' if 'libx264' in encoders else '不可用'}")
    print(f"微软雅黑字体: {'可用' if Path(r'C:\Windows\Fonts\msyh.ttc').is_file() else '未检测到'}")
    try:
        from transformers import AutoProcessor

        AutoProcessor.from_pretrained(MODEL_ID, local_files_only=True)
        print(f"Whisper 处理器缓存: 可用（{MODEL_ID}）")
    except Exception:
        print(f"Whisper 处理器缓存: 未找到；首次运行请加 --download-model")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="本地 Whisper 转写、人工校词、硬字幕压制和可选合并。")
    commands = parser.add_subparsers(dest="command", required=True)

    p_prepare = commands.add_parser("prepare", help="本地转写，生成待人工校订的 CSV")
    p_prepare.add_argument("videos", nargs="*", type=Path, help="一个或多个本地视频")
    p_prepare.add_argument("--job", type=Path, required=True, help="新任务目录")
    p_prepare.add_argument("--language", default="chinese", help="Whisper 识别语言，默认 chinese")
    p_prepare.add_argument("--download-model", action="store_true", help="模型缓存缺失时从 Hugging Face 下载权重")
    p_prepare.add_argument("--resume", action="store_true", help="跳过已有 CSV，续跑未完成的视频")
    p_prepare.set_defaults(func=prepare)

    p_render = commands.add_parser("render", help="读取校订 CSV，生成 SRT、硬字幕视频和可选合并视频")
    p_render.add_argument("--job", type=Path, required=True, help="prepare 生成的任务目录")
    p_render.add_argument("--render-dir", type=Path, help="渲染输出目录，默认 job/rendered")
    p_render.add_argument("--merge", action="store_true", help="各段完成后按输入顺序 stream copy 合并")
    p_render.add_argument("--encoder", choices=("auto", "nvenc", "libx264"), default="auto")
    p_render.add_argument("--font-name", default="Microsoft YaHei")
    p_render.add_argument("--font-size", type=int, default=18)
    p_render.add_argument("--outline", type=float, default=1.2)
    p_render.add_argument("--shadow", type=float, default=0.5)
    p_render.add_argument("--margin-v", type=int, default=15)
    p_render.set_defaults(func=render)

    p_doctor = commands.add_parser("doctor", help="检查本机运行环境和模型缓存")
    p_doctor.set_defaults(func=doctor)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except (ToolError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
