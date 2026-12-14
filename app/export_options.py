"""Video texture sizing and frame selection for an export copy."""
import base64
import math

from PIL import Image
import engine as E
import effects as F
from job_control import no_cancel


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


def prepare_video(project, fps_limit, scale, *, checkpoint=no_cancel):
    """Update an isolated export copy, keeping layer geometry and clip duration."""
    for layer in project['layers']:
        if layer.get('hidden'):
            continue
        motion = F.particle_mode(layer)
        if motion != 'static':
            indices, fps = frame_plan(F.particle_frames(layer), F.PARTICLE_FPS, fps_limit)
            frames = []
            for sample, index in enumerate(indices):
                checkpoint()
                frame = (F.particle_image(layer, sample / fps) if motion == 'loop'
                         else F.particle_frame(layer, index))
                frames.append(frame)
            layer['texture_playback'] = 'state' if motion == 'gesture' else 'loop'
        elif layer.get('frames'):
            frames, fps = frame_plan(layer['frames'], layer.get('video_fps', 12), fps_limit)
        else:
            continue
        if scale != 1:
            resized = []
            for frame in frames:
                checkpoint()
                resized.append(resize_texture(frame, scale))
            frames = resized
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
