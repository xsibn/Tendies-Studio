"""Video texture sizing and frame selection for an export copy."""
import base64
import math

from PIL import Image
import engine as E


def frame_plan(frames, source_fps, fps_limit):
    fps = float(source_fps)
    if not math.isfinite(fps) or fps <= 0:
        raise ValueError('Invalid video FPS')
    count = len(frames)
    if not fps_limit or fps <= fps_limit:
        return frames, fps
    retained = max(1, math.floor(count * fps_limit / fps))
    if retained == 1:
        return frames[:1], fps / count
    indices = [round(index * (count - 1) / (retained - 1)) for index in range(retained)]
    return [frames[index] for index in indices], fps * retained / count


def prepare_video(project, fps_limit, scale):
    """Update an isolated export copy, keeping layer geometry and clip duration."""
    for layer in project['layers']:
        if layer.get('hidden') or not layer.get('frames'):
            continue
        frames, fps = frame_plan(layer['frames'], layer.get('video_fps', 12), fps_limit)
        if scale != 1:
            frames = [resize_texture(frame, scale) for frame in frames]
            # Effect radii are specified in texture pixels.
            effects = layer.get('effects')
            if effects:
                for key in ('blur', 'glow', 'feather'):
                    if key in effects:
                        effects[key] *= scale
        layer.update(frames=frames, video_fps=fps, image=frames[0])
    return project


def resize_texture(frame, scale):
    image = E.decode(frame)
    size = tuple(max(1, round(length * scale)) for length in image.size)
    resized = image.resize(size, Image.Resampling.LANCZOS)
    return base64.b64encode(E.png(resized)).decode('ascii')
