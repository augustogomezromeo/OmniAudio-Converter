"""The conversion pipeline: the single entry point both the CLI and the GUI call."""

import time

from omniaudio.core.errors import FFmpegNotFoundError
from omniaudio.core.events import CancelToken, EventCallback, ProgressEvent, Stage, ignore_events
from omniaudio.core.ffmpeg_locator import FFmpegTools, locate
from omniaudio.core.models import ConversionPlan, ConversionRequest, ConversionResult, Mode
from omniaudio.core.planner import plan_conversion
from omniaudio.core.probe import probe
from omniaudio.core.transcode import build_command, run_ffmpeg

PARTIAL_SUFFIX = ".part"


def prepare(
    request: ConversionRequest,
    tools: FFmpegTools,
    *,
    on_event: EventCallback = ignore_events,
) -> ConversionPlan:
    """Probe the input and decide exactly what will be done (nothing is written)."""
    on_event(ProgressEvent(Stage.PROBING, message=f"Reading {request.input_path.name}"))
    info = probe(tools, request.input_path)
    plan = plan_conversion(request, info)
    if plan.encoder is not None and plan.encoder not in tools.encoders:
        raise FFmpegNotFoundError(
            f"The FFmpeg in use ({tools.ffmpeg}) has no {plan.encoder} encoder, "
            f"which {plan.format.name} needs. Run `omniaudio ffmpeg install` to get a "
            "complete build."
        )
    return plan


def execute(
    plan: ConversionPlan,
    tools: FFmpegTools,
    *,
    on_event: EventCallback = ignore_events,
    cancel: CancelToken | None = None,
) -> ConversionResult:
    """Run a plan. The output appears only once it is complete (no half-written files)."""
    cancel = cancel or CancelToken()
    output = plan.output_path
    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_name(output.name + PARTIAL_SUFFIX)
    started = time.monotonic()
    try:
        run_ffmpeg(
            build_command(tools, plan, partial),
            total_seconds=plan.source.duration,
            on_event=on_event,
            cancel=cancel,
        )
        on_event(ProgressEvent(Stage.FINALIZING, message="Saving file"))
        partial.replace(output)
    finally:
        partial.unlink(missing_ok=True)
    elapsed = time.monotonic() - started
    on_event(ProgressEvent(Stage.DONE, 1, 1, message=str(output)))
    return ConversionResult(
        output_path=output,
        mode=plan.mode,
        duration=plan.source.duration,
        elapsed=elapsed,
    )


def convert(
    request: ConversionRequest,
    *,
    tools: FFmpegTools | None = None,
    on_event: EventCallback = ignore_events,
    cancel: CancelToken | None = None,
) -> ConversionResult:
    """Locate FFmpeg (installing it if needed), plan and run one conversion."""
    tools = tools or locate(on_event=on_event)
    plan = prepare(request, tools, on_event=on_event)
    return execute(plan, tools, on_event=on_event, cancel=cancel)


__all__ = ["Mode", "convert", "execute", "prepare"]
