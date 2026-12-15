"""Browser-compatible video encoding utilities."""

import shutil
import subprocess
from pathlib import Path


def encode_browser_video(
    input_path: str | Path,
    output_path: str | Path,
) -> Path:
    """Convert a video into browser-compatible H.264 MP4."""

    source = Path(input_path)
    destination = Path(output_path)

    if not source.is_file():
        raise FileNotFoundError(
            f"Input video not found: {source}"
        )

    if source.resolve() == destination.resolve():
        raise ValueError(
            "Input and output paths must be different."
        )

    ffmpeg = shutil.which("ffmpeg")

    if ffmpeg is None:
        raise RuntimeError("FFmpeg is not installed.")

    destination.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary = destination.with_name(
        destination.stem + ".encoding.mp4"
    )

    command = [
        ffmpeg,
        "-hide_banner",
        "-loglevel", "error",
        "-y",
        "-i", str(source),
        "-map", "0:v:0",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "23",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        "-an",
        str(temporary),
    ]

    try:
        subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
        )

        if (
            not temporary.is_file()
            or temporary.stat().st_size == 0
        ):
            raise RuntimeError(
                "FFmpeg generated an invalid output."
            )

        temporary.replace(destination)

    except subprocess.CalledProcessError as error:
        raise RuntimeError(
            f"Video encoding failed: {error.stderr}"
        ) from error

    finally:
        temporary.unlink(missing_ok=True)

    return destination
