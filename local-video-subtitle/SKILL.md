---
name: local-video-subtitle
description: Transcribe local videos with Whisper, create a timestamped review transcript, and burn corrected subtitles into video. Use for local video transcription and hard-subtitle workflows; clarify if the user wants a selectable subtitle track instead.
---

# Local Video Subtitle

Use the bundled `scripts/video_subtitle.py` for the established local workflow. It transcribes with `openai/whisper-large-v3-turbo`, creates an editable review CSV, renders hard subtitles with FFmpeg, and can concatenate compatible outputs.

## Workflow

1. Resolve the skill folder and run `python <skill-folder>/scripts/video_subtitle.py doctor`. Check that the input videos exist and choose a new job directory. Keep source videos read-only.
2. Run `prepare --job <job-directory> <video...>`. If a transcription was interrupted, use the same job and inputs with `--resume`; completed review CSVs are preserved.
3. Review each `review/*_校订.csv`. Check the whole transcript for misheard words, names, topic terminology, and unclear passages. Edit `text`; adjust `start` or `end` only when the subtitle timing is visibly wrong. Do not invent private names; retain an uncertainty marker when the audio is unclear.
4. After review, run `render --job <job-directory>`. Add `--merge` only when the user wants one combined file. The script validates media metadata and refuses to overwrite existing outputs; use a new `--render-dir` for another render.
5. Report the transcript, SRT, MP4, and `report.json` paths. Do not show a video preview if the user asked to receive text only.

The helper renders **hard subtitles** burned into the picture. If the user wants selectable subtitles, clarify that requirement and use a soft-subtitle workflow instead of silently burning them in.

## Local processing and dependencies

- The helper expects `torch`, `transformers`, `numpy`, `ffmpeg`, and `ffprobe` to be available. If any are missing, report the missing dependency and ask before installing anything.
- It loads cached model weights locally by default. Use `--download-model` only when the user has authorized fetching the Whisper weights from Hugging Face. This flag downloads model assets; it does not upload video or audio.
- Never upload or send source media unless the user explicitly names the destination and asks for that transfer.
- Do not overwrite source files or an existing job. If an output path already exists, choose a new path or ask before any destructive change.

## Commands

```powershell
python <skill-folder>\scripts\video_subtitle.py doctor
python <skill-folder>\scripts\video_subtitle.py prepare --job <job-directory> <video1> <video2>
python <skill-folder>\scripts\video_subtitle.py render --job <job-directory> --merge
```

See the script's `--help` output for `--download-model`, `--resume`, encoder, subtitle style, and output-directory options.
